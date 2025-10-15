import sqlite3

DB_PATH = "doorlock_as.db"

print("=" * 50)
print("DB 수정 스크립트 시작")
print("=" * 50)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# 현재 컬럼 확인
cur.execute("PRAGMA table_info(branch)")
columns = [col[1] for col in cur.fetchall()]

print(f"\n현재 branch 테이블 컬럼:")
for col in columns:
    print(f"  - {col}")

# billing_type 컬럼 추가
if 'billing_type' not in columns:
    print("\n🔄 billing_type 컬럼 추가 중...")
    try:
        cur.execute("ALTER TABLE branch ADD COLUMN billing_type TEXT DEFAULT '현금영수증'")
        cur.execute("UPDATE branch SET billing_type = '현금영수증' WHERE billing_type IS NULL")
        conn.commit()
        print("✅ billing_type 컬럼 추가 완료!")
    except Exception as e:
        print(f"❌ 오류 발생: {e}")
else:
    print("\n✅ billing_type 컬럼이 이미 존재합니다.")

# 업데이트 후 확인
cur.execute("PRAGMA table_info(branch)")
columns_after = [col[1] for col in cur.fetchall()]

print(f"\n업데이트 후 branch 테이블 컬럼:")
for col in columns_after:
    print(f"  - {col}")

# 지점 데이터 확인
cur.execute("SELECT id, branch_name, billing_type FROM branch")
branches = cur.fetchall()

if branches:
    print(f"\n현재 등록된 지점 ({len(branches)}개):")
    for b in branches:
        print(f"  ID: {b[0]}, 지점명: {b[1]}, 세금유형: {b[2]}")
else:
    print("\n등록된 지점이 없습니다.")

conn.close()

print("\n" + "=" * 50)
print("완료! 이제 streamlit run as_app.py 를 실행하세요.")
print("=" * 50)