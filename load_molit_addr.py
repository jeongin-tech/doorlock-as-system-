# load_molit_addr.py
# 사용법:
#  python load_molit_addr.py --addr A.txt --road R.txt --jibun J.txt --extra D.txt --detail E.txt
# (파일명은 예시. 파이프(|) 구분, 헤더 없음 가정)

import argparse, sqlite3, pandas as pd, os, sys

def load_pipe(con, table, cols, path, chunksize=200_000):
    cur = con.cursor()
    cur.execute(f"DROP TABLE IF EXISTS {table}")
    cur.execute(f"CREATE TABLE {table} ({', '.join([c+' TEXT' for c in cols])})")
    total = 0
    for chunk in pd.read_csv(path, sep="|", header=None, dtype=str, chunksize=chunksize, engine="python"):
        chunk.columns = cols[:len(chunk.columns)]
        chunk.to_sql(table, con, if_exists="append", index=False)
        total += len(chunk)
        print(f"[{table}] +{len(chunk)} (누적 {total})")
    return total

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--addr",   required=True, help="주소(도로명주소) 파일(B)")
    p.add_argument("--road",   required=True, help="도로명코드 파일(A)")
    p.add_argument("--jibun",  required=True, help="지번 파일(C)")
    p.add_argument("--extra",  required=True, help="부가정보 파일(D)")
    p.add_argument("--detail", required=True, help="상세주소 파일(E) - 스크린샷의 컬럼 구조")
    p.add_argument("--db", default="doorlock_as.db")
    args = p.parse_args()

    if not all(os.path.exists(getattr(args,k)) for k in ["addr","road","jibun","extra","detail"]):
        print("입력 파일 경로 확인 필요")
        sys.exit(1)

    con = sqlite3.connect(args.db)
    cur = con.cursor()
    cur.execute("PRAGMA foreign_keys=ON;")
    cur.execute("PRAGMA journal_mode=WAL;")
    cur.execute("PRAGMA synchronous=NORMAL;")

    # A: 도로명코드 (가이드 컬럼 예시: 시도명, 시군구명, 읍면동명, 도로명, 도로명코드, 읍면동일련번호 등)
    A_cols = ["sido_nm","sigungu_nm","emd_nm","road_nm","road_cd","emd_seq"]
    load_pipe(con, "molit_road", A_cols, args.road)

    # B: 주소(도로명주소) (도로명코드, 읍면동일련번호, 지하여부, 건물본번, 건물부번, 건물관리번호, 기초구역번호 등)
    B_cols = ["road_cd","emd_seq","und_yn","bld_main","bld_sub","bld_mgt_no","zip_no"]
    load_pipe(con, "molit_addr", B_cols, args.addr)

    # C: 지번 (건물관리번호, 법정동코드, 대표여부 등)
    C_cols = ["bld_mgt_no","bdong_cd","repr_yn"]
    load_pipe(con, "molit_jibun", C_cols, args.jibun)

    # D: 부가정보 (건물관리번호, 공동주택여부, 시군구용건물명 등)
    D_cols = ["bld_mgt_no","apt_yn","sgg_bld_nm"]
    load_pipe(con, "molit_extra", D_cols, args.extra)

    # E: 상세주소 (스크린샷 기준 컬럼명 → 영문스네이크 변환)
    E_cols = [
        "sigungu_cd","dong_seq_no","floor_seq_no","ho_seq_no","ho_sfx_seq_no",
        "dong_nm","floor_nm","ho_nm","ho_sfx_nm",
        "und_yn",              # 지하구분(0 일반, 1 지하)
        "bld_mgt_no",
        "bdong_cd","road_cd","und_yn2",  # 지하여부(도로주소 Key3) - 일부 배포본에 둘 다 있을 수 있어 예비로 둠
        "bld_main","bld_sub"
    ]
    load_pipe(con, "molit_detail", E_cols, args.detail)

    # 인덱스
    cur.executescript("""
    CREATE INDEX IF NOT EXISTS idx_addr_keys ON molit_addr(road_cd, emd_seq, bld_mgt_no);
    CREATE INDEX IF NOT EXISTS idx_road_keys ON molit_road(road_cd, emd_seq);
    CREATE INDEX IF NOT EXISTS idx_jibun_bld ON molit_jibun(bld_mgt_no);
    CREATE INDEX IF NOT EXISTS idx_extra_bld ON molit_extra(bld_mgt_no);
    CREATE INDEX IF NOT EXISTS idx_detail_keys ON molit_detail(bld_mgt_no, road_cd, bld_main, bld_sub);
    """)

    # 가이드 3.3 로직과 동일한 조인 View (SQLite 표현)
    cur.execute("DROP VIEW IF EXISTS vw_molit_addr_full")
    cur.execute("""
    CREATE VIEW vw_molit_addr_full AS
    SELECT DISTINCT
      B.zip_no                                          AS zip_no,
      A.sido_nm                                         AS sido_nm,
      A.sigungu_nm                                      AS sigungu_nm,
      A.emd_nm                                          AS emd_nm,
      A.road_nm                                         AS road_nm,
      B.und_yn                                          AS und_yn,
      B.bld_main                                        AS bld_main,
      B.bld_sub                                         AS bld_sub,
      C.bdong_cd                                        AS bdong_cd,
      D.apt_yn                                          AS apt_yn,
      D.sgg_bld_nm                                      AS sgg_bld_nm,
      -- 도로명주소 조합 (가이드 CASE/DECODE를 SQLite로 치환)
      TRIM(
        COALESCE(A.sido_nm,'') || ' ' ||
        COALESCE(A.sigungu_nm,'') ||
        CASE WHEN (A.emd_nm IS NOT NULL AND A.emd_nm!='' AND A.emd_seq IS '0') THEN (' '||A.emd_nm) ELSE '' END || ' ' ||
        COALESCE(A.road_nm,'') || ' ' ||
        CASE B.und_yn WHEN '1' THEN '지하' WHEN '2' THEN '공중' WHEN '3' THEN '수상' ELSE '' END ||
        CASE WHEN B.bld_main IS NOT NULL THEN B.bld_main ELSE '' END ||
        CASE WHEN B.bld_sub IS NOT NULL AND B.bld_sub!='0' AND B.bld_sub!='' THEN '-'||B.bld_sub ELSE '' END ||
        CASE 
          WHEN A.emd_seq='0' AND IFNULL(D.apt_yn,'0')='1' AND IFNULL(D.sgg_bld_nm,'')!='' THEN ' ('||D.sgg_bld_nm||')'
          WHEN A.emd_seq='1' AND IFNULL(D.apt_yn,'0')='0' AND IFNULL(A.emd_nm,'')!='' THEN ' ('||A.emd_nm||')'
          WHEN A.emd_seq='1' AND IFNULL(D.apt_yn,'0')='1' THEN ' ('||COALESCE(A.emd_nm,'')||CASE WHEN IFNULL(D.sgg_bld_nm,'')!='' THEN ', '||D.sgg_bld_nm ELSE '' END||')'
          ELSE ''
        END
      )                                                  AS road_addr,
      -- 상세주소 조합
      TRIM(
        COALESCE(E.dong_nm,'') ||
        CASE E.und_yn WHEN '1' THEN ' 지하' ELSE '' END ||
        CASE WHEN IFNULL(E.floor_nm,'')!='' THEN ' '||E.floor_nm||'층' ELSE '' END ||
        CASE WHEN IFNULL(E.ho_nm,'')!='' THEN ' '||E.ho_nm||'호' ELSE '' END ||
        CASE WHEN IFNULL(E.ho_sfx_nm,'')!='' THEN ' '||E.ho_sfx_nm ELSE '' END
      )                                                  AS detail_addr,
      B.bld_mgt_no                                       AS bld_mgt_no
    FROM molit_road A
    JOIN molit_addr B
      ON A.road_cd=B.road_cd AND A.emd_seq=B.emd_seq
    JOIN molit_jibun C
      ON B.bld_mgt_no=C.bld_mgt_no AND IFNULL(C.repr_yn,'1')='1'
    LEFT JOIN molit_extra D
      ON B.bld_mgt_no=D.bld_mgt_no
    LEFT JOIN molit_detail E
      ON B.bld_mgt_no=E.bld_mgt_no
     AND B.road_cd=E.road_cd
     AND B.bld_main=E.bld_main
     AND IFNULL(B.bld_sub,'0')=IFNULL(E.bld_sub,'0');
    """)

    # 빠른 검색용 FTS
    cur.execute("DROP TABLE IF EXISTS addr_fts")
    cur.execute("CREATE VIRTUAL TABLE addr_fts USING fts5(road_addr, detail_addr, content='vw_molit_addr_full', content_rowid='rowid')")
    cur.execute("INSERT INTO addr_fts(rowid, road_addr, detail_addr) SELECT rowid, road_addr, detail_addr FROM vw_molit_addr_full")

    con.commit()
    print("완료: vw_molit_addr_full / addr_fts 준비")
    con.close()

if __name__ == "__main__":
    main()
