# load_addr_from_rnaddrkor.py
# 사용법:
#   python load_addr_from_rnaddrkor.py --addr_dir "C:\Users\...\202509_도로명주소 한글_전체분" --db "C:\Users\...\doorlock_as.db"
import argparse, os, glob, sqlite3, pandas as pd

# rnaddrkor_* 파일 열 정의(여유 컬럼명으로 받고 필요한 것만 사용)
B_COLS = [f"b{i:02d}" for i in range(1, 40)]  # 최대 39열 가정

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--addr_dir", required=True, help="rnaddrkor_*.txt 파일들이 있는 폴더")
    ap.add_argument("--db", default="doorlock_as.db")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.addr_dir, "rnaddrkor_*.txt")))
    if not files:
        raise SystemExit("rnaddrkor_*.txt 파일이 없습니다. 경로를 확인하세요.")

    con = sqlite3.connect(args.db)
    cur = con.cursor()
    cur.execute("PRAGMA journal_mode=WAL;")
    cur.execute("PRAGMA synchronous=NORMAL;")

    # 원본 수용 테이블
    cur.execute("DROP TABLE IF EXISTS rnaddrkor_raw")
    cur.execute("CREATE TABLE rnaddrkor_raw (" + ",".join([f"{c} TEXT" for c in B_COLS]) + ");")
    con.commit()

    # 대용량 청크 적재
    total = 0
    for path in files:
        print(f"[load] {os.path.basename(path)}")
        loaded = False
        for enc in ("utf-8-sig", "cp949", "euc-kr", "latin1"):
            try:
                for chunk in pd.read_csv(
                    path,
                    sep="|",
                    header=None,
                    dtype=str,
                    chunksize=200_000,
                    engine="python",
                    encoding=enc,
                    encoding_errors="ignore"  # pandas 버전에 따라 없으면 제거
                ):
                    cols = B_COLS[:len(chunk.columns)]
                    chunk.columns = cols
                    chunk.to_sql("rnaddrkor_raw", con, if_exists="append", index=False)
                    total += len(chunk)
                loaded = True
                print(f"  → encoding='{enc}' OK")
                break
            except UnicodeDecodeError:
                print(f"  → encoding='{enc}' 실패, 다음 시도")
                continue
        if not loaded:
            raise UnicodeDecodeError(f"인코딩 자동 판별 실패: {path}", b"", 0, 0, "unsupported encoding")
    print(f"총 적재: {total} 행")

    # 인덱스(검색 키 위주)
    cur.executescript("""
    CREATE INDEX IF NOT EXISTS idx_rn_bld  ON rnaddrkor_raw(b01,b13,b14);
    CREATE INDEX IF NOT EXISTS idx_rn_code ON rnaddrkor_raw(b10);
    """)

    # 조합 뷰: B만으로 도로명주소 생성
    # 매핑: (샘플 기준)
    # b01=bld_mgt_no, b03=sido_nm, b04=sigungu_nm, b05=emd_nm,
    # b10=road_cd, b11=road_nm, b12=und_yn, b13=bld_main, b14=bld_sub,
    # b16=sgg_bld_nm(있을수도), b17=zip_no
    cur.execute("DROP VIEW IF EXISTS vw_addr_basic")
    cur.execute(r"""
    CREATE VIEW vw_addr_basic AS
    SELECT
      b01 AS bld_mgt_no,
      b03 AS sido_nm,
      b04 AS sigungu_nm,
      b05 AS emd_nm,
      b10 AS road_cd,
      b11 AS road_nm,
      COALESCE(b12,'0') AS und_yn,
      b13 AS bld_main,
      COALESCE(NULLIF(b14,''),'0') AS bld_sub,
      b16 AS sgg_bld_nm,
      b17 AS zip_no,
      -- 도로명주소 문자열
      TRIM(
        COALESCE(b03,'') || ' ' || COALESCE(b04,'') ||
        CASE WHEN IFNULL(b05,'')!='' THEN ' '||b05 ELSE '' END || ' ' ||
        COALESCE(b11,'') || ' ' ||
        CASE b12 WHEN '1' THEN '지하' WHEN '2' THEN '공중' WHEN '3' THEN '수상' ELSE '' END ||
        COALESCE(b13,'') ||
        CASE WHEN COALESCE(b14,'0')!='0' AND b14!='' THEN '-'||b14 ELSE '' END ||
        CASE WHEN IFNULL(b16,'')!='' THEN ' ('||b16||')' ELSE '' END
      ) AS road_addr
    FROM rnaddrkor_raw;
    """)

    # FTS(전문검색)
    cur.execute("DROP TABLE IF EXISTS addr_basic_fts")
    cur.execute("CREATE VIRTUAL TABLE addr_basic_fts USING fts5(road_addr, content='vw_addr_basic', content_rowid='rowid')")
    cur.execute("INSERT INTO addr_basic_fts(rowid, road_addr) SELECT rowid, road_addr FROM vw_addr_basic")
    con.commit()

    print("완료: vw_addr_basic / addr_basic_fts 준비")
    con.close()

if __name__ == "__main__":
    main()
