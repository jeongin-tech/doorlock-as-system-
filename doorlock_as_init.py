import sqlite3

def init_db(db_path="doorlock_as.db"):
    """도어락 AS 관리 시스템 데이터베이스 초기화"""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()
    
    # ==================== 사용자/권한 관리 ====================
    # 1) 사용자 테이블 (로그인/권한)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        name TEXT NOT NULL,
        role TEXT CHECK(role IN ('관리자', '지점', '기사')) DEFAULT '지점',
        branch_id INTEGER,
        phone TEXT,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (branch_id) REFERENCES branch(id) ON DELETE SET NULL
    );
    """)
    
    # 2) 수정 이력 로그 (감사 로그)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT,
        table_name TEXT,
        record_id INTEGER,
        old_value TEXT,
        new_value TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    # ==================== 기준정보 관리 ====================
    # 3) 지점 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS branch (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch_code TEXT UNIQUE,
        branch_name TEXT NOT NULL,
        manager TEXT,
        phone TEXT,
        address TEXT,
        region TEXT,
        billing_type TEXT CHECK(billing_type IN ('세금계산서', '현금영수증')) DEFAULT '현금영수증',
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 4) 제품 모델 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS product_model (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_code TEXT UNIQUE NOT NULL,
        model_name TEXT NOT NULL,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 5) 증상 코드 테이블 (대분류-코드-상세명)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS symptom_code (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL,
        code TEXT UNIQUE NOT NULL,
        description TEXT NOT NULL,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 6) 자재 코드 테이블 (코드 + 단가)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS material_code (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        material_code TEXT UNIQUE NOT NULL,
        material_name TEXT NOT NULL,
        unit_price REAL DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # ==================== AS 접수 관리 ====================
    # 7) AS 접수 테이블 (대폭 확장)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS as_reception (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT,
        reception_number TEXT UNIQUE NOT NULL,
        
        customer_name TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        address_detail TEXT,
        
        model_code TEXT,
        symptom_category TEXT,
        symptom_code TEXT,
        symptom_description TEXT,
        detail_content TEXT,
        
        branch_id INTEGER,
        branch_name TEXT,
        
        registrant_id INTEGER,
        registrant_name TEXT,
        
        request_date TEXT,
        install_date TEXT,
        complete_date TEXT,
        
        status TEXT CHECK(status IN ('접수', '완료', '검수완료')) DEFAULT '접수',
        payment_type TEXT,
        
        attachment_path TEXT,
        
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        
        FOREIGN KEY (branch_id) REFERENCES branch(id) ON DELETE SET NULL,
        FOREIGN KEY (registrant_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    # 8) AS 처리 자재 사용 내역
    cur.execute("""
    CREATE TABLE IF NOT EXISTS as_material_usage (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reception_id INTEGER NOT NULL,
        material_code TEXT NOT NULL,
        material_name TEXT NOT NULL,
        quantity INTEGER DEFAULT 1,
        unit_price REAL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (reception_id) REFERENCES as_reception(id) ON DELETE CASCADE
    );
    """)
    
    # 9) AS 처리 결과 (인건비 포함)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS as_result (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reception_id INTEGER NOT NULL,
        technician_id INTEGER,
        technician_name TEXT,
        result TEXT,
        labor_cost REAL DEFAULT 0,
        labor_reason TEXT,
        completed_at TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (reception_id) REFERENCES as_reception(id) ON DELETE CASCADE,
        FOREIGN KEY (technician_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    # ==================== 재고 관리 ====================
    # 10) 지점별 재고 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch_id INTEGER NOT NULL,
        material_code TEXT NOT NULL,
        material_name TEXT NOT NULL,
        quantity INTEGER DEFAULT 0,
        warehouse TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (branch_id) REFERENCES branch(id) ON DELETE CASCADE
    );
    """)
    
    # 11) 입출고 이력
    cur.execute("""
    CREATE TABLE IF NOT EXISTS inventory_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch_id INTEGER,
        material_code TEXT,
        material_name TEXT,
        type TEXT CHECK(type IN ('입고', '출고', '조정')) NOT NULL,
        quantity INTEGER NOT NULL,
        before_qty INTEGER DEFAULT 0,
        after_qty INTEGER DEFAULT 0,
        reason TEXT,
        user_id INTEGER,
        log_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (branch_id) REFERENCES branch(id) ON DELETE SET NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    # ==================== 인건비 관리 ====================
    # 12) 월별 인건비 집계
    cur.execute("""
    CREATE TABLE IF NOT EXISTS labor_cost_monthly (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        branch_id INTEGER,
        branch_name TEXT,
        year_month TEXT NOT NULL,
        total_labor_cost REAL DEFAULT 0,
        job_count INTEGER DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (branch_id) REFERENCES branch(id) ON DELETE SET NULL
    );
    """)
    
    # ==================== VOC/통계 ====================
    # 13) VOC 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS voc (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reception_id INTEGER,
        category TEXT CHECK(category IN ('칭찬', '불만', '제안', '문의')),
        content TEXT NOT NULL,
        user_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (reception_id) REFERENCES as_reception(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    # 14) 품질 통계 (모델×증상)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS quality_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_code TEXT,
        symptom_code TEXT,
        symptom_category TEXT,
        count INTEGER DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # ==================== 인덱스 생성 ====================
    # 성능 최적화를 위한 인덱스
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reception_number ON as_reception(reception_number);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reception_branch ON as_reception(branch_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reception_status ON as_reception(status);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reception_date ON as_reception(request_date);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_inventory_branch ON inventory(branch_id);")
    
    conn.commit()
    conn.close()
    print("✅ doorlock_as.db 생성/검증 완료 (14개 테이블 + 인덱스)")

def init_master_data(db_path="doorlock_as.db"):
    """기준정보 초기 데이터 생성"""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # 관리자 계정 생성 (비밀번호: admin1234)
    cur.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
    if cur.fetchone()[0] == 0:
        cur.execute("""
            INSERT INTO users (username, password, name, role, phone)
            VALUES ('admin', 'admin1234', '시스템관리자', '관리자', '010-0000-0000')
        """)
        print("✅ 관리자 계정 생성 (ID: admin, PW: admin1234)")
    
    # 제품 모델 초기 데이터
    models = [
        ('K100', 'K100'),
        ('L100', 'L100'),
        ('U100', 'U100'),
        ('DG4', '도어벨G4'),
        ('BH', '배스히터'),
        ('LGDL', 'LG도어락'),
        ('ETC', '기타'),
    ]
    for code, name in models:
        cur.execute("SELECT COUNT(*) FROM product_model WHERE model_code=?", (code,))
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO product_model (model_code, model_name) VALUES (?, ?)", (code, name))
    print("✅ 제품 모델 초기 데이터 생성")
    
    # 증상 코드 초기 데이터
    symptoms = [
        ('1. 설치', 'I-001', '자가 설치 불량'),
        ('1. 설치', 'I-002', '기사 설치 불량'),
        ('1. 설치', 'I-003', '결로 발생'),
        ('1. 설치', 'I-004', '설치 후 배터리 커버 안 열림'),
        ('1. 설치', 'I-005', '도어락 본체 흔들림 / 고정 불량'),
        ('2. 외관/포장/공정', 'O-001', '기구물 불량 (부품/구성품 누락 포함)'),
        ('2. 외관/포장/공정', 'O-002', '외관 스크래치 / 찍힘 / 파손'),
        ('2. 외관/포장/공정', 'O-003', '포장재 파손'),
        ('3. 사용자 요인', 'U-001', '사용법 미숙으로 정상 사용 불가'),
        ('3. 사용자 요인', 'U-002', '관리자 권한 분실 / 복구 불가'),
        ('3. 사용자 요인', 'U-003', '초기화 / 등록 시 관리자 비밀번호 분실'),
        ('4. 전원/배터리', 'P-001', '전원 무감 / 부팅 불가'),
        ('4. 전원/배터리', 'P-002', '비상 전원(9V) 인가 시 무감'),
        ('4. 전원/배터리', 'P-003', '설치 후 건전지 과소모'),
        ('4. 전원/배터리', 'P-004', '배터리 잔량 표시 오류'),
        ('4. 전원/배터리', 'P-005', '전원 부족 / 이상 알람 발생'),
        ('4. 전원/배터리', 'P-006', '배터리 방전'),
        ('5. 모티스/핸들', 'M-001', '인증 후 모티스 동작 불가'),
        ('5. 모티스/핸들', 'M-002', '푸쉬풀 핸들 동작 불량 (데드볼트 미연동)'),
        ('5. 모티스/핸들', 'M-003', '문 개방 시 경보 알람 발생'),
        ('5. 모티스/핸들', 'M-004', '스트라이크-데드볼트 간섭으로 개방 불량'),
        ('6. 잠금/해정', 'L-001', '잠금 해제 불가 (지문/비번/NFC/BT 전체)'),
        ('6. 잠금/해정', 'L-002', '내부 잠금 설정 후 관리자 호출 멘트 발생'),
        ('6. 잠금/해정', 'L-003', '수동 잠금 버튼 무감'),
        ('7. 등록/세팅', 'R-001', '지문 인식 / 등록 불가'),
        ('7. 등록/세팅', 'R-002', 'NFC 카드 인식 불가'),
        ('7. 등록/세팅', 'R-003', '스마트폰 페어링 불가'),
        ('7. 등록/세팅', 'R-004', '초기 비밀번호 오류 / 등록 불가'),
        ('7. 등록/세팅', 'R-005', '내부·외부 기기 간 페어링 불량'),
        ('7. 등록/세팅', 'R-006', '리셋 버튼 동작 불량'),
        ('8. 키패드/버튼', 'K-001', '키패드 무감 / 먹통'),
        ('8. 키패드/버튼', 'K-002', '특정 / 일부 키 터치 불가'),
        ('8. 키패드/버튼', 'K-003', '외부 터치 반응(소리만) 있으나 무반응'),
        ('8. 키패드/버튼', 'K-004', '특정 키 또는 전체 LED 점등 불량'),
        ('8. 키패드/버튼', 'K-005', '리셋키 무감'),
        ('9. 음성/출력', 'V-001', '터치음 / 안내멘트 미출력'),
        ('9. 음성/출력', 'V-002', '음성 찢어짐 / 버벅거림'),
        ('10. 통신/연결', 'C-001', 'Aqara App 연동 불량'),
        ('10. 통신/연결', 'C-002', '스마트싱스 연동 불량'),
        ('10. 통신/연결', 'C-003', 'Hub 연동 불량'),
        ('10. 통신/연결', 'C-004', '펌웨어 업데이트 실패 / 중단'),
        ('11. 기타', 'E-001', '월패드 연동 불량'),
        ('11. 기타', 'E-002', '구분 외 특이 사항'),
    ]
    for cat, code, desc in symptoms:
        cur.execute("SELECT COUNT(*) FROM symptom_code WHERE code=?", (code,))
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO symptom_code (category, code, description) VALUES (?, ?, ?)", (cat, code, desc))
    print("✅ 증상 코드 초기 데이터 생성")
    
    # 자재 코드 초기 데이터
    materials = [
        ('00027', '솔리티 G메카 모티스(K100)', 150000),
        ('00028', 'K100 인바디', 120000),
        ('00029', 'K100 아웃바디', 80000),
        ('00032', 'K100 제니스형 스트라이커', 30000),
        ('00043', 'K100 일반샤프트', 15000),
        ('00044', 'K100 건전지 뚜껑', 5000),
        ('00026', '이랜시스 단방향 모티스(L100)', 140000),
        ('00030', 'L100 인바디', 110000),
        ('00031', 'L100 아웃바디', 75000),
        ('00033', 'L100 제니스형 스트라이커 B형', 32000),
        ('00034', 'L100 해외용 롱샤프트', 20000),
        ('00035', 'L100 샤프트(일반, 제니스 공용)', 18000),
        ('00042', 'L100 일반샤프트', 16000),
        ('00044', '월패드 연동기 RF447', 45000),
    ]
    for code, name, price in materials:
        cur.execute("SELECT COUNT(*) FROM material_code WHERE material_code=?", (code,))
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO material_code (material_code, material_name, unit_price) VALUES (?, ?, ?)", (code, name, price))
    print("✅ 자재 코드 초기 데이터 생성")
    
    conn.commit()
    conn.close()
    print("✅ 기준정보 초기화 완료")

if __name__ == "__main__":
    init_db()
    init_master_data()