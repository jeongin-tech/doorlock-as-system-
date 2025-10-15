# migrate_branch_login.py
import sqlite3, hashlib, os

DB = "doorlock_as.db"
assert os.path.exists(DB), f"{DB} 파일이 현재 폴더에 없습니다."

conn = sqlite3.connect(DB)
cur = conn.cursor()

# 현재 컬럼 목록
cur.execute("PRAGMA table_info(branch)")
cols = {r[1] for r in cur.fetchall()}

def add_col(name, typ):
    if name not in cols:
        cur.execute(f"ALTER TABLE branch ADD COLUMN {name} {typ};")
        print(f"ADDED COLUMN: {name} {typ}")
        cols.add(name)

# 필요한 컬럼 강제 보강
add_col("login_id", "TEXT")
add_col("password_hash", "TEXT")
add_col("password_salt", "TEXT")
add_col("role", "TEXT DEFAULT 'branch'")
add_col("manager", "TEXT")  # 혹시 없으면 추가

# UNIQUE 인덱스로 유일성 보장
cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_branch_login_id ON branch(login_id);")
print("ENSURED UNIQUE INDEX: idx_branch_login_id (login_id)")

# 기본 관리자 계정이 없으면 생성
salt = "adm_salt"
pw_hash = hashlib.sha256((salt + "admin123").encode("utf-8")).hexdigest()
cur.execute("""
INSERT INTO branch (branch_name, manager, region, biz_no, technician_name, phone1, address, billing_type,
                    login_id, password_hash, password_salt, role)
SELECT '관리자','관리자','본사','000-00-00000','관리자','000-0000-0000','본사','세금계산서',
       'admin', ?, ?, 'admin'
WHERE NOT EXISTS (SELECT 1 FROM branch WHERE login_id='admin');
""", (pw_hash, salt))
print("ENSURED ADMIN: admin / admin123")

conn.commit()
conn.close()
print("DONE.")
