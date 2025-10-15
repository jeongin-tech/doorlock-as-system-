import sqlite3

DB_PATH = "doorlock_as.db"

def update_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 추가할 컬럼 목록
    columns_to_add = [
        "ALTER TABLE as_result ADD COLUMN quality_checked INTEGER DEFAULT 0",
        "ALTER TABLE as_result ADD COLUMN quality_result TEXT",
        "ALTER TABLE as_result ADD COLUMN quality_symptom_category TEXT",
        "ALTER TABLE as_result ADD COLUMN quality_symptom_code TEXT",
        "ALTER TABLE as_result ADD COLUMN quality_symptom_description TEXT",
        "ALTER TABLE as_result ADD COLUMN quality_note TEXT",
        "ALTER TABLE as_result ADD COLUMN quality_checked_by INTEGER",
        "ALTER TABLE as_result ADD COLUMN quality_checked_at TEXT"
    ]
    
    for i, sql in enumerate(columns_to_add, 1):
        try:
            cursor.execute(sql)
            print(f"✅ {i}. 컬럼 추가 성공: {sql.split('ADD COLUMN')[1].split()[0]}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print(f"⏭️  {i}. 이미 존재하는 컬럼: {sql.split('ADD COLUMN')[1].split()[0]}")
            else:
                print(f"❌ {i}. 오류 발생: {e}")
    
    conn.commit()
    conn.close()
    print("\n✅ 데이터베이스 업데이트 완료!")

if __name__ == "__main__":
    print("🔧 데이터베이스 업데이트 시작...\n")
    update_database()
    input("\n아무 키나 눌러 종료...")