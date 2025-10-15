import streamlit as st
import os

# Streamlit Cloud용 임시 디렉토리 설정
if not os.path.exists("uploads"):
    os.makedirs("uploads", exist_ok=True)

# DB 경로를 임시 디렉토리로 설정
DB_PATH = "doorlock_as.db"

# 배포 환경 확인
def is_cloud_environment():
    return os.getenv('STREAMLIT_RUNTIME_ENV') == 'cloud'

if is_cloud_environment():
    st.warning("⚠️ 클라우드 환경에서는 재시작 시 데이터가 초기화됩니다. 프로덕션 환경에서는 PostgreSQL 등 외부 DB를 사용하세요.")

import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, date, timedelta
from doorlock_as_init import init_db, init_master_data
import io, os

DB_PATH = "doorlock_as.db"

# ==================== 대한민국 행정구역 데이터 (시/도 → 시·군·구) ====================
KOREA_REGIONS = {
    "서울특별시": [
        "강남구","강동구","강북구","강서구","관악구","광진구","구로구","금천구","노원구","도봉구",
        "동대문구","동작구","마포구","서대문구","서초구","성동구","성북구","송파구","양천구","영등포구",
        "용산구","은평구","종로구","중구","중랑구"
    ],
    "부산광역시": [
        "강서구","금정구","기장군","남구","동구","동래구","부산진구","북구","사상구","사하구",
        "서구","수영구","연제구","영도구","중구","해운대구"
    ],
    "대구광역시": ["남구","달서구","달성군","동구","북구","서구","수성구","중구"],
    "인천광역시": ["강화군","계양구","미추홀구","남동구","동구","부평구","서구","연수구","옹진군","중구"],
    "광주광역시": ["광산구","남구","동구","북구","서구"],
    "대전광역시": ["대덕구","동구","서구","유성구","중구"],
    "울산광역시": ["남구","동구","북구","울주군","중구"],
    "세종특별자치시": ["세종시"],
    "경기도": [
        "가평군","고양시 덕양구","고양시 일산동구","고양시 일산서구","과천시","광명시","광주시","구리시",
        "군포시","김포시","남양주시","동두천시","부천시","성남시 분당구","성남시 수정구","성남시 중원구",
        "수원시 권선구","수원시 영통구","수원시 장안구","수원시 팔달구","시흥시","안산시 단원구","안산시 상록구",
        "안성시","안양시 동안구","안양시 만안구","양주시","양평군","여주시","연천군","오산시",
        "용인시 기흥구","용인시 수지구","용인시 처인구","의왕시","의정부시","이천시","파주시","평택시",
        "포천시","하남시","화성시"
    ],
    "강원특별자치도": [
        "강릉시","고성군","동해시","삼척시","속초시","양구군","양양군","영월군","원주시","인제군",
        "정선군","철원군","춘천시","태백시","평창군","홍천군","화천군","횡성군"
    ],
    "충청북도": [
        "괴산군","단양군","보은군","영동군","옥천군","음성군","제천시","증평군","진천군",
        "청주시 상당구","청주시 서원구","청주시 청원구","청주시 흥덕구","충주시"
    ],
    "충청남도": [
        "계룡시","공주시","금산군","논산시","당진시","보령시","부여군","서산시","서천군",
        "아산시","예산군","천안시 동남구","천안시 서북구","청양군","태안군","홍성군"
    ],
    "전라북도": [
        "고창군","군산시","김제시","남원시","무주군","부안군","순창군","완주군",
        "익산시","임실군","장수군","전주시 덕진구","전주시 완산구","정읍시","진안군"
    ],
    "전라남도": [
        "강진군","고흥군","곡성군","광양시","구례군","나주시","담양군","목포시","무안군",
        "보성군","순천시","신안군","여수시","영광군","영암군","완도군","장성군","장흥군",
        "진도군","함평군","해남군","화순군"
    ],
    "경상북도": [
        "경산시","경주시","고령군","구미시","군위군","김천시","문경시","봉화군","상주시",
        "성주군","안동시","영덕군","영양군","영주시","영천시","예천군","울릉군","울진군",
        "의성군","청도군","청송군","칠곡군","포항시 남구","포항시 북구"
    ],
    "경상남도": [
        "거제시","거창군","고성군","김해시","남해군","밀양시","사천시","산청군","양산시",
        "의령군","진주시","창녕군","창원시 마산합포구","창원시 마산회원구","창원시 성산구",
        "창원시 의창구","창원시 진해구","통영시","하동군","함안군","함양군","합천군"
    ],
    "제주특별자치도": ["서귀포시","제주시"]
}

# ==================== 공통 유틸 ====================
@st.cache_resource
def get_connection():
    init_db(DB_PATH)
    init_master_data(DB_PATH)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def run_query(query, params=(), to_df=False, fetch_one=False):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    if to_df:
        if cur.description:
            cols = [c[0] for c in cur.description]
            rows = cur.fetchall()
            return pd.DataFrame(rows, columns=cols)
        return pd.DataFrame()
    elif fetch_one:
        return cur.fetchone()
    else:
        conn.commit()
        return cur.lastrowid

def generate_reception_number():
    today = date.today().strftime("%Y%m%d")
    result = run_query(
        "SELECT COUNT(*) as cnt FROM as_reception WHERE reception_number LIKE ?",
        (f"{today}%",),
        fetch_one=True
    )
    count = result[0] if result else 0
    return f"{today}({count + 1})"

def log_audit(user_id, action, table_name, record_id, old_value="", new_value=""):
    run_query(
        "INSERT INTO audit_log (user_id, action, table_name, record_id, old_value, new_value) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, action, table_name, record_id, old_value, new_value)
    )

def download_excel(df, filename="export.xlsx"):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    output.seek(0)
    return output

def send_sms_notification(phone, message):
    print(f"📱 SMS 발송: {phone} - {message}")
    pass

# ==================== 로그인 ====================
def init_session_state():
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
    if 'user' not in st.session_state:
        st.session_state.user = None

def login_page():
    st.title("🔐 도어락 AS 관리 시스템")
    st.subheader("로그인")
    with st.form("login_form"):
        username = st.text_input("아이디", placeholder="아이디를 입력하세요")
        password = st.text_input("비밀번호", type="password", placeholder="비밀번호를 입력하세요")
        submitted = st.form_submit_button("로그인", use_container_width=True)
        if submitted:
            user = run_query(
                "SELECT * FROM users WHERE username=? AND password=? AND is_active=1",
                (username, password),
                to_df=True
            )
            if not user.empty:
                st.session_state.logged_in = True
                st.session_state.user = user.iloc[0].to_dict()
                st.success(f"✅ {user.iloc[0]['name']}님 환영합니다!")
                st.rerun()
            else:
                st.error("❌ 아이디 또는 비밀번호가 올바르지 않습니다.")

def logout():
    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()

# ==================== 팝업: 접수 수정 ====================
@st.dialog("접수 내역 수정", width="large")
def edit_reception_dialog(reception_number, user):
    detail = run_query("SELECT * FROM as_reception WHERE reception_number=?", (reception_number,), to_df=True)
    if detail.empty:
        st.error("해당 접수 내역을 찾을 수 없습니다.")
        return
    row = detail.iloc[0]

    st.info(f"**접수번호:** {row['reception_number']} | **등록자:** {row['registrant_name']} | **등록일:** {row['created_at']}")

    # 첨부파일 표시 (개선)
    apath = (row.get('attachment_path') or "").strip()
    if apath:
        st.markdown("---")
        st.markdown("### 📎 첨부파일")
        if os.path.exists(apath):
            fname = os.path.basename(apath)
            with open(apath, "rb") as f:
                st.download_button("📥 첨부파일 다운로드", f, file_name=fname, use_container_width=True)
            ext = os.path.splitext(apath)[1].lower()
            if ext in [".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"]:
                st.image(apath, caption=fname, use_column_width=True)
            elif ext == ".pdf":
                st.info(f"📄 PDF 파일: {fname}")
        else:
            st.warning(f"⚠️ 첨부파일을 찾을 수 없습니다: {fname if 'fname' in locals() else apath}")
        st.markdown("---")

    st.markdown("### 📋 고객 정보")
    cols = st.columns(3)
    e_customer = cols[0].text_input("고객명*", row['customer_name'], key="edit_customer")
    e_phone    = cols[1].text_input("전화번호*", row['phone'] or "", key="edit_phone")
    e_order    = cols[2].text_input("주문번호", row['order_number'] or "", key="edit_order")

    e_address = st.text_input("주소", row['address'] or "", key="edit_address")
    e_address_detail = st.text_input("상세주소", row['address_detail'] or "", key="edit_address_detail")

    st.markdown("### 🔧 제품 및 증상")
    cols2 = st.columns(3)
    models = run_query("SELECT model_code, model_name FROM product_model", to_df=True)
    model_options = dict(zip(models['model_code'], models['model_name'])) if not models.empty else {}
    e_model = cols2[0].selectbox("제품 모델", list(model_options.keys()) if model_options else [],
                                 index=list(model_options.keys()).index(row['model_code']) if model_options and row['model_code'] in model_options else 0,
                                 format_func=lambda x: model_options.get(x, x), key="edit_model")

    symptoms = run_query("SELECT category, code, description FROM symptom_code", to_df=True)
    symptom_categories = sorted(symptoms['category'].unique(), key=lambda x: int(x.split('.')[0]) if isinstance(x,str) and '.' in x else 999) if not symptoms.empty else []
    e_symptom_cat = cols2[1].selectbox("증상 대분류", symptom_categories,
                                       index=symptom_categories.index(row['symptom_category']) if row['symptom_category'] in symptom_categories else 0,
                                       key="edit_symptom_cat")
    filtered_symptoms = symptoms[symptoms['category'] == e_symptom_cat] if not symptoms.empty else pd.DataFrame()
    symptom_options = dict(zip(filtered_symptoms['code'], filtered_symptoms['description'])) if not filtered_symptoms.empty else {}
    e_symptom_code = cols2[2].selectbox("증상 상세", list(symptom_options.keys()) if symptom_options else [],
                                        index=list(symptom_options.keys()).index(row['symptom_code']) if symptom_options and row['symptom_code'] in symptom_options else 0,
                                        format_func=lambda x: f"{x} - {symptom_options.get(x,'')}", key="edit_symptom_code")

    st.markdown("### 📅 기타")
    cols3 = st.columns(3)
    status_options = ["접수","완료","검수완료"] if user['role']=='관리자' else ["접수","완료"]
    current_status = row['status'] if row['status'] in status_options else "접수"
    e_status = cols3[0].selectbox("상태*", status_options, index=status_options.index(current_status), key="edit_status")
    payment_options = ["무상","유상","유무상현장확인","출장비유상/부품비무상"]
    e_payment = cols3[1].selectbox("유무상", payment_options,
                                   index=payment_options.index(row['payment_type']) if row['payment_type'] in payment_options else 0,
                                   key="edit_payment")
    e_install_date = cols3[2].date_input("설치일자",
                                         value=pd.to_datetime(row['install_date']).date() if row['install_date'] else None,
                                         key="edit_install_date")
    e_detail = st.text_area("상세 내용", row['detail_content'] or "", height=100, key="edit_detail")

    cols_btn = st.columns([1,1,2])
    if cols_btn[0].button("💾 저장", type="primary", use_container_width=True):
        old_status = row['status']; complete_date = None
        if e_status == '완료' and old_status != '완료':
            complete_date = str(date.today())
        run_query("""
            UPDATE as_reception
            SET customer_name=?, phone=?, order_number=?, address=?, address_detail=?,
                model_code=?, symptom_category=?, symptom_code=?, symptom_description=?,
                detail_content=?, status=?, payment_type=?, install_date=?, complete_date=?,
                updated_at=CURRENT_TIMESTAMP
            WHERE reception_number=?
        """, (e_customer, e_phone, e_order, e_address, e_address_detail, e_model, e_symptom_cat,
              e_symptom_code, symptom_options.get(e_symptom_code, ""), e_detail, e_status, e_payment,
              str(e_install_date) if e_install_date else None, complete_date, reception_number))
        log_audit(user['id'], 'UPDATE', 'as_reception', row['id'], old_status, e_status)
        st.success("✅ 수정 완료!"); st.rerun()
    if cols_btn[1].button("❌ 취소", use_container_width=True):
        st.rerun()

# ==================== 팝업: 처리 결과 등록 ====================
@st.dialog("처리 결과 등록", width="large")
def result_registration_dialog(reception_number, user):
    detail = run_query("SELECT * FROM as_reception WHERE reception_number=?", (reception_number,), to_df=True)
    if detail.empty:
        st.error("해당 접수 내역을 찾을 수 없습니다."); return
    row = detail.iloc[0]

    st.markdown("### 📋 접수 정보")
    c1,c2,c3 = st.columns(3)
    c1.info(f"**접수번호**  \n{row['reception_number']}  \n**고객명**  \n{row['customer_name']}  \n**전화**  \n{row['phone']}")
    c2.info(f"**모델**  \n{row['model_code']}  \n**접수 시 증상**  \n{(row['symptom_description'] or '')[:24]}…")
    c3.success(f"**현재 상태**  \n{row['status']}")

    # 첨부파일 표시 (개선)
    apath = (row.get('attachment_path') or "").strip()
    if apath:
        st.markdown("---")
        st.markdown("### 📎 첨부파일")
        if os.path.exists(apath):
            fname = os.path.basename(apath)
            with open(apath, "rb") as f:
                st.download_button("📥 첨부파일 다운로드", f, file_name=fname, use_container_width=True)
            ext = os.path.splitext(apath)[1].lower()
            if ext in [".png",".jpg",".jpeg",".webp",".gif",".bmp"]:
                st.image(apath, caption=fname, use_column_width=True)
            elif ext == ".pdf":
                st.info(f"📄 PDF 파일: {fname}")
        else:
            st.warning(f"⚠️ 첨부파일을 찾을 수 없습니다: {fname if 'fname' in locals() else apath}")
        st.markdown("---")

    payment_type = row['payment_type'] or ""
    
    # 실제 증상 수정 기능 추가
    st.markdown("### 🩺 실제 증상 (현장 확인 후 수정 가능)")
    st.caption("💡 접수 시 증상과 실제 현장 증상이 다를 경우 여기서 수정하세요. 품질/VOC 통계는 이 정보를 기준으로 집계됩니다.")
    
    symptoms = run_query("SELECT category, code, description FROM symptom_code ORDER BY code", to_df=True)
    if not symptoms.empty:
        def extract_number(cat):
            try: return int(cat.split('.')[0])
            except: return 999
        sorted_categories = sorted(symptoms['category'].unique(), key=extract_number)
    else:
        sorted_categories = []
    
    cols_symptom = st.columns(2)
    # 기본값: 접수 시 입력된 증상
    default_cat = row['symptom_category'] if row['symptom_category'] in sorted_categories else (sorted_categories[0] if sorted_categories else None)
    actual_symptom_cat = cols_symptom[0].selectbox(
        "실제 증상 대분류*", 
        sorted_categories,
        index=sorted_categories.index(default_cat) if default_cat in sorted_categories else 0,
        key="actual_symptom_cat"
    )
    
    filtered_symptoms = symptoms[symptoms['category'] == actual_symptom_cat] if not symptoms.empty else pd.DataFrame()
    symptom_options = dict(zip(filtered_symptoms['code'], filtered_symptoms['description'])) if not filtered_symptoms.empty else {}
    
    if symptom_options:
        default_code = row['symptom_code'] if row['symptom_code'] in symptom_options else list(symptom_options.keys())[0]
        actual_symptom_code = cols_symptom[1].selectbox(
            "실제 증상 상세*",
            list(symptom_options.keys()),
            index=list(symptom_options.keys()).index(default_code) if default_code in symptom_options else 0,
            format_func=lambda x: f"{x} - {symptom_options[x]}",
            key="actual_symptom_code"
        )
        actual_symptom_desc = symptom_options.get(actual_symptom_code, "")
    else:
        actual_symptom_code = row['symptom_code']
        actual_symptom_desc = row['symptom_description']
        cols_symptom[1].warning("증상 데이터가 없습니다")
    
    # 증상 변경 여부 알림
    if actual_symptom_code != row['symptom_code']:
        st.warning(f"⚠️ 증상이 변경되었습니다: **{row['symptom_code']}** → **{actual_symptom_code}**")
    
    st.markdown("### 🔧 처리 결과 입력")
    result_text = st.text_area("처리 내용", height=100, placeholder="작업 내용을 상세히 입력하세요", key="result_text")

    st.markdown("**사용 자재**")
    materials = run_query("SELECT material_code, material_name, unit_price FROM material_code ORDER BY material_code", to_df=True)
    selected_materials = []
    for i in range(5):
        cols = st.columns([3,1,2])
        if not materials.empty:
            opt = dict(zip(materials['material_code'], materials['material_name']))
            selected_mat = cols[0].selectbox(f"자재 {i+1}", ["선택안함"] + list(opt.keys()),
                                             format_func=lambda x: opt.get(x, x), key=f"result_mat_{i}")
            if selected_mat != "선택안함":
                qty = cols[1].number_input("수량", min_value=1, value=1, key=f"result_qty_{i}")
                wholesale_price = materials.loc[materials['material_code']==selected_mat, 'unit_price'].values[0]
                display_price = 0 if payment_type in ("무상","출장비유상/부품비무상") else wholesale_price
                cols[2].metric("단가", f"{display_price:,.0f}원")
                selected_materials.append({"code": selected_mat, "name": opt[selected_mat], "qty": qty, "price": display_price})

    if selected_materials:
        total_material_cost = sum(m["price"]*m["qty"] for m in selected_materials)
        st.info(f"자재비 합계: {total_material_cost:,.0f}원")

    st.markdown("### 💰 인건비")
    c = st.columns(2)
    labor_cost = c[0].number_input("인건비(원)", min_value=0, value=0, step=10_000, key="result_labor")
    labor_reason = c[1].selectbox("인건비 사유", ["선택안함","야간1","야간2","야간3","파손","장거리1","장거리2","장거리3","주말","기타"])

    st.divider(); st.warning("⚠️ 저장 시 상태가 **'검수완료'** 로 변경됩니다. (인건비 정산 반영)")
    b1,b2,_ = st.columns([1,1,2])
    if b1.button("✅ 저장하고 완료 처리", type="primary", use_container_width=True):
        try:
            # as_result 테이블에 실제 증상 정보 저장 시도
            try:
                result_id = run_query("""
                    INSERT INTO as_result 
                    (reception_id, technician_id, technician_name, result, labor_cost, labor_reason, 
                     actual_symptom_category, actual_symptom_code, actual_symptom_description, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (int(row['id']), user['id'], user['name'], result_text, labor_cost,
                      None if labor_reason=="선택안함" else labor_reason,
                      actual_symptom_cat, actual_symptom_code, actual_symptom_desc, str(date.today())))
                st.info("✅ 실제 증상 정보가 저장되었습니다.")
            except Exception as e:
                # 컬럼이 없는 경우 기존 방식으로 저장
                result_id = run_query("""
                    INSERT INTO as_result (reception_id, technician_id, technician_name, result, labor_cost, labor_reason, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (int(row['id']), user['id'], user['name'], result_text, labor_cost,
                      None if labor_reason=="선택안함" else labor_reason, str(date.today())))
                st.warning("⚠️ 실제 증상 정보는 저장되지 않았습니다. DB 업데이트가 필요합니다.")
            
            for m in selected_materials:
                run_query("""
                    INSERT INTO as_material_usage (reception_id, material_code, material_name, quantity, unit_price)
                    VALUES (?, ?, ?, ?, ?)
                """, (int(row['id']), m['code'], m['name'], m['qty'], m['price']))
            
            run_query("UPDATE as_reception SET status='검수완료', complete_date=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                      (str(date.today()), int(row['id'])))
            
            log_audit(user['id'], 'INSERT', 'as_result', result_id, '', reception_number)
            st.success("✅ 처리 결과 저장 완료!"); st.balloons(); st.rerun()
        except Exception as e:
            st.error(f"❌ 저장 실패: {e}")
    if b2.button("❌ 취소", use_container_width=True):
        st.rerun()

# ==================== 메인 앱 ====================
def main_app():
    user = st.session_state.user
    role = user['role']
    branch_id = user['branch_id']

    st.sidebar.title(f"👤 {user['name']} ({role})")
    st.sidebar.caption(f"소속: {user.get('branch_name', '본사')}")
    st.sidebar.markdown("---")
    
    # 권한별 메뉴 구성
    if role == '관리자':
        # 관리자는 모든 메뉴 표시
        menu = st.sidebar.radio("메뉴", [
            "📊 대시보드",
            "📝 AS 접수 등록",
            "📋 접수 내역 조회",
            "🔧 접수 결과 등록",
            "📦 재고/입출고 관리",
            "📚 백데이터 조회",
            "─────────────",  # 시각적 구분선
            "📈 품질/VOC 통계",
            "🔍 검수 결과",
            "🏢 지점 관리",
            "🏷️ 자재 코드 관리",
            "💰 인건비 관리",
            "👤 사용자 관리"
        ])
        
        # 구분선 선택 방지
        if menu == "─────────────":
            menu = "📊 대시보드"
            
    else:  # 사용자 권한
        menu = st.sidebar.radio("메뉴", [
            "📊 대시보드",
            "📝 AS 접수 등록",
            "📋 접수 내역 조회",
            "🔧 접수 결과 등록",
            "📦 재고 관리",
            "📚 백데이터 조회"
        ])

    # 로그아웃
    st.sidebar.markdown("---")
    if st.sidebar.button("🚪 로그아웃", use_container_width=True): 
        logout()

    # 라우팅
    if   menu == "📊 대시보드":            page_dashboard(user, role, branch_id)
    elif menu == "📝 AS 접수 등록":        page_reception_register(user)
    elif menu == "📋 접수 내역 조회":      page_reception_list(user, role, branch_id)
    elif menu == "🔧 접수 결과 등록":      page_result_register(user, role, branch_id)
    elif menu == "📚 백데이터 조회":       page_legacy_data(user)  # 모든 사용자 접근 가능
    elif menu == "🔍 검수 결과":
        if role == '관리자':
            page_quality_inspection(user, role, branch_id)
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")
    elif menu == "🏢 지점 관리":           
        if role == '관리자':
            page_branch_manage()
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")
    elif menu in ("📦 재고/입출고 관리", "📦 재고 관리"):
        page_inventory_manage(user, role, branch_id)
    elif menu == "🏷️ 자재 코드 관리":
        if role == '관리자':
            page_material_code_manage()
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")
    elif menu == "💰 인건비 관리":
        if role == '관리자':
            page_labor_cost_manage()
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")
    elif menu == "📈 품질/VOC 통계":
        if role == '관리자':
            page_quality_stats(role, branch_id)
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")
    elif menu == "👤 사용자 관리":
        if role == '관리자':
            page_user_manage()
        else:
            st.error("⛔ 관리자 권한이 필요합니다.")

# ==================== 페이지 1: 대시보드 ====================
def page_dashboard(user, role, branch_id):
    st.title("📊 대시보드")
    where_clause = "" if role == '관리자' else f"WHERE branch_id = {branch_id}"
    c1,c2,c3,c4 = st.columns(4)
    total     = run_query(f"SELECT COUNT(*) as cnt FROM as_reception {where_clause}", to_df=True)
    waiting   = run_query(f"SELECT COUNT(*) as cnt FROM as_reception {where_clause} {'AND' if where_clause else 'WHERE'} status='접수'", to_df=True)
    complete  = run_query(f"SELECT COUNT(*) as cnt FROM as_reception {where_clause} {'AND' if where_clause else 'WHERE'} status='완료'", to_df=True)
    inspected = run_query(f"SELECT COUNT(*) as cnt FROM as_reception {where_clause} {'AND' if where_clause else 'WHERE'} status='검수완료'", to_df=True)
    c1.metric("전체 접수", f"{total['cnt'][0]}건")
    c2.metric("접수 대기", f"{waiting['cnt'][0]}건")
    c3.metric("완료",      f"{complete['cnt'][0]}건")
    c4.metric("검수완료",  f"{inspected['cnt'][0]}건")
    st.divider()
    
    st.subheader("🕐 최근 접수 내역")
    recent_df = run_query(f"""
        SELECT reception_number, customer_name, phone, model_code, symptom_code, symptom_description, 
               branch_name, registrant_name, status, request_date
        FROM as_reception
        {where_clause}
        ORDER BY created_at DESC
        LIMIT 10
    """, to_df=True)
    
    if not recent_df.empty:
        # 헤더
        header_cols = st.columns([0.9, 1.1, 1.2, 1, 1, 2.2, 1.2, 0.9, 0.8, 0.9])
        headers = ["접수번호", "고객명", "전화번호", "모델", "증상코드", "증상 상세", "지점", "등록자", "상태", "요청일"]
        for col, name in zip(header_cols, headers):
            col.markdown(f"**{name}**")
        st.markdown("---")
        
        # 데이터 행
        for _, row in recent_df.iterrows():
            with st.container():
                cols = st.columns([0.9, 1.1, 1.2, 1, 1, 2.2, 1.2, 0.9, 0.8, 0.9])
                
                cols[0].write(row['reception_number'])
                cols[1].write(row['customer_name'])
                cols[2].write(row['phone'])
                cols[3].write(row['model_code'])
                cols[4].write(row['symptom_code'])
                
                # 증상 상세
                symptom_desc = row['symptom_description'] or ""
                if len(symptom_desc) > 25:
                    cols[5].write(symptom_desc[:25] + "...")
                else:
                    cols[5].write(symptom_desc)
                
                cols[6].write(row['branch_name'])
                cols[7].write(row['registrant_name'] or "-")
                
                # 상태별 색상
                status = row['status']
                if status == '접수':
                    cols[8].info(status)
                elif status == '완료':
                    cols[8].success(status)
                elif status == '검수완료':
                    cols[8].success(f"✅ {status}")
                else:
                    cols[8].write(status)
                
                cols[9].write(row['request_date'])
                
                # 행 구분선
                st.markdown('<div style="border-bottom: 1px solid #e0e0e0; margin: 4px 0;"></div>', unsafe_allow_html=True)
    else:
        st.info("접수 내역이 없습니다.")

# ==================== 페이지 2: AS 접수 등록 ====================
def page_reception_register(user):
    st.title("📝 AS 접수 등록")

    branches = run_query("SELECT id, branch_name FROM branch", to_df=True)
    models   = run_query("SELECT model_code, model_name FROM product_model", to_df=True)
    symptoms = run_query("SELECT category, code, description FROM symptom_code ORDER BY code", to_df=True)

    if not symptoms.empty:
        def extract_number(cat):
            try: return int(cat.split('.')[0])
            except: return 999
        sorted_categories = sorted(symptoms['category'].unique(), key=extract_number)
    else:
        sorted_categories = []

    st.markdown("### 📋 고객 정보")
    cols1 = st.columns([2, 2, 2])
    customer_name = cols1[0].text_input("고객명*", placeholder="홍길동")
    phone         = cols1[1].text_input("전화번호*", placeholder="010-1234-5678")
    order_number  = cols1[2].text_input("주문번호", placeholder="선택사항")

    # ===== 주소: 시/도, 시·군·구 드롭다운 + 상세주소 자유 입력 =====
    st.markdown("### 🏠 주소")
    caddr1, caddr2, caddr3 = st.columns([2,2,6])
    sido_list = list(KOREA_REGIONS.keys())
    sel_sido = caddr1.selectbox("시/도*", options=sido_list, index=0)
    sgg_list = KOREA_REGIONS.get(sel_sido, [])
    sel_sgg  = caddr2.selectbox("시·군·구*", options=sgg_list, index=0 if sgg_list else None)
    addr_free = caddr3.text_input("상세주소(자유 입력)*", placeholder="도로명, 건물명/동·층·호 등")
    st.caption("※ 주소는 저장 시 `시/도 시·군·구 상세주소`로 합쳐집니다.")

    st.markdown("### 🔧 제품 및 증상 정보")
    cols2 = st.columns([2, 2, 2])
    model_options = dict(zip(models['model_code'], models['model_name'])) if not models.empty else {}
    selected_model = cols2[0].selectbox("제품 모델*", options=list(model_options.keys()) if model_options else [],
                                        format_func=lambda x: model_options.get(x, x))
    symptom_category = cols2[1].selectbox("증상 대분류*", options=sorted_categories)
    filtered_symptoms = symptoms[symptoms['category'] == symptom_category] if not symptoms.empty else pd.DataFrame()
    symptom_options = dict(zip(filtered_symptoms['code'], filtered_symptoms['description'])) if not filtered_symptoms.empty else {}
    if symptom_options:
        selected_symptom_code = cols2[2].selectbox("증상 상세*", options=list(symptom_options.keys()),
                                                   format_func=lambda x: f"{x} - {symptom_options[x]}")
    else:
        selected_symptom_code = None
        cols2[2].warning("증상 데이터가 없습니다")

    with st.form("reception_form"):
        cols3 = st.columns([2, 2, 2])
        install_date = cols3[0].date_input("설치일자", value=None)
        request_date = cols3[1].date_input("요청일*", value=date.today())
        payment_options = ["무상", "유상", "유무상현장확인", "출장비유상/부품비무상"]
        payment_type = cols3[2].selectbox("유무상 구분*", payment_options)

        if user['role'] == '관리자':
            branch_options = dict(zip(branches['id'], branches['branch_name'])) if not branches.empty else {}
            selected_branch = st.selectbox("담당 지점*", options=list(branch_options.keys()) if branch_options else [],
                                          format_func=lambda x: branch_options.get(x, str(x)))
        else:
            selected_branch = user['branch_id']
            st.info(f"담당 지점: {user.get('branch_name', '미지정')}")

        detail_content = st.text_area("상세 내용", placeholder="증상에 대한 추가 설명을 입력하세요", height=100)
        uploaded_file = st.file_uploader("첨부파일", type=['jpg','jpeg','png','pdf','xlsx','docx'])

        submitted = st.form_submit_button("✅ 접수 등록", use_container_width=True)
        if submitted:
            if not (customer_name and phone and addr_free and sel_sido and sel_sgg):
                st.error("❌ 고객명/전화번호/주소(시·도/시·군·구/상세)를 모두 입력하세요.")
            elif not selected_symptom_code:
                st.error("❌ 증상을 선택해주세요.")
            else:
                os.makedirs("uploads", exist_ok=True)
                attachment_path = ""
                reception_number = generate_reception_number()
                if uploaded_file:
                    fname = f"{reception_number}_{uploaded_file.name}"
                    attachment_path = os.path.join("uploads", fname)
                    with open(attachment_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())

                address = f"{sel_sido} {sel_sgg} {addr_free}".strip()
                branch_name = run_query("SELECT branch_name FROM branch WHERE id=?", (selected_branch,), fetch_one=True)
                branch_name = branch_name[0] if branch_name else ""

                rid = run_query("""
                    INSERT INTO as_reception
                    (order_number, reception_number, customer_name, phone, address, address_detail,
                     model_code, symptom_category, symptom_code, symptom_description, detail_content,
                     branch_id, branch_name, registrant_id, registrant_name, request_date, install_date,
                     status, payment_type, attachment_path)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (order_number, reception_number, customer_name, phone, address, addr_free,
                      selected_model, symptom_category, selected_symptom_code,
                      symptom_options.get(selected_symptom_code, ""),
                      detail_content, selected_branch, branch_name, user['id'], user['name'],
                      str(request_date), str(install_date) if install_date else None,
                      '접수', payment_type, attachment_path))

                log_audit(user['id'], 'INSERT', 'as_reception', rid, '', reception_number)
                branch_phone = run_query("SELECT phone FROM branch WHERE id=?", (selected_branch,), fetch_one=True)
                if branch_phone and branch_phone[0]:
                    send_sms_notification(branch_phone[0], f"[AS접수] {reception_number} - {customer_name} ({phone})")
                st.success(f"✅ 접수 등록 완료! (접수번호: {reception_number})"); st.balloons()

# ==================== 페이지 3: 접수 내역 조회 ====================
def page_reception_list(user, role, branch_id):
    st.title("📋 접수 내역 조회")
    
    # 테이블 스타일링 CSS
    st.markdown("""
        <style>
        .reception-table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            font-size: 14px;
        }
        .reception-table thead {
            background-color: #f0f2f6;
            font-weight: bold;
        }
        .reception-table th {
            padding: 12px 8px;
            text-align: center;
            border: 2px solid #333;
            border-bottom: 3px solid #333;
        }
        .reception-table td {
            padding: 10px 8px;
            text-align: center;
            border: 1px solid #e0e0e0;
        }
        .reception-table tbody tr:hover {
            background-color: #f8f9fa;
        }
        .reception-row {
            border-bottom: 1px solid #e0e0e0;
            padding: 8px 0;
            margin: 4px 0;
        }
        </style>
    """, unsafe_allow_html=True)
    
    with st.expander("🔎 검색 조건", expanded=True):
        cols = st.columns([3, 2, 2, 2])
        search_keyword = cols[0].text_input("통합검색 (고객명/전화번호)", placeholder="이름 또는 전화번호 입력")
        date_from = cols[1].date_input("시작일", value=date.today() - timedelta(days=7))
        date_to   = cols[2].date_input("종료일", value=date.today())
        status_filter = cols[3].selectbox("상태", ["전체", "접수", "완료", "검수완료"])

    page = st.number_input("페이지", min_value=1, value=1, step=1)
    per_page = 20; offset = (page - 1) * per_page

    where, params = [], []
    if role != '관리자':
        where.append("branch_id = ?"); params.append(branch_id)
    where.extend(["request_date >= ?", "request_date <= ?"]); params.extend([str(date_from), str(date_to)])
    if status_filter != "전체":
        where.append("status = ?"); params.append(status_filter)
    if search_keyword:
        where.append("(customer_name LIKE ? OR phone LIKE ?)"); params.extend([f"%{search_keyword}%", f"%{search_keyword}%"])
    where_clause = "WHERE " + " AND ".join(where) if where else ""

    total_count = run_query(f"SELECT COUNT(*) as cnt FROM as_reception {where_clause}", tuple(params), fetch_one=True)[0]
    df = run_query(f"""
        SELECT reception_number, customer_name, phone, address, model_code, 
               symptom_code, symptom_description, branch_name, registrant_name, status, request_date, created_at
        FROM as_reception
        {where_clause}
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    """, tuple(params + [per_page, offset]), to_df=True)

    st.caption(f"총 {total_count}건 (현재 페이지: {page} / {(total_count + per_page - 1) // per_page})")
    
    if not df.empty:
        excel_data = download_excel(df)
        st.download_button(
            "📥 엑셀 다운로드",
            data=excel_data,
            file_name=f"AS접수내역_{date.today()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        st.markdown("### 📋 접수 목록 (✏️ 버튼 클릭 시 수정 팝업)")
        
        # 헤더
        header_cols = st.columns([0.8, 1, 1.2, 1, 1, 2.2, 1, 1, 0.8, 0.9, 0.6])
        headers = ["접수번호", "고객명", "전화번호", "모델", "증상코드", "증상 상세", "지점", "등록자", "상태", "요청일", "수정"]
        for col, name in zip(header_cols, headers):
            col.markdown(f"**{name}**")
        
        st.markdown("---")
        
        # 데이터 행
        for idx, row in df.iterrows():
            # 배경색 효과를 위한 컨테이너
            with st.container():
                cols = st.columns([0.8, 1, 1.2, 1, 1, 2.2, 1, 1, 0.8, 0.9, 0.6])
                
                cols[0].write(row['reception_number'])
                cols[1].write(row['customer_name'])
                cols[2].write(row['phone'])
                cols[3].write(row['model_code'])
                cols[4].write(row['symptom_code'])
                
                # 증상 상세 - 긴 텍스트 처리
                symptom_desc = row['symptom_description'] or ""
                if len(symptom_desc) > 25:
                    cols[5].write(symptom_desc[:25] + "...")
                    cols[5].caption(f"💡 {symptom_desc}")
                else:
                    cols[5].write(symptom_desc)
                
                cols[6].write(row['branch_name'])
                cols[7].write(row['registrant_name'] or "-")
                
                # 상태별 색상
                status = row['status']
                if status == '접수':
                    cols[8].info(status)
                elif status == '완료':
                    cols[8].success(status)
                elif status == '검수완료':
                    cols[8].success(f"✅ {status}")
                else:
                    cols[8].write(status)
                
                cols[9].write(row['request_date'])
                
                if cols[10].button("✏️", key=f"edit_{row['reception_number']}", use_container_width=True):
                    edit_reception_dialog(row['reception_number'], user)
                
                # 행 구분선
                st.markdown('<div style="border-bottom: 1px solid #e0e0e0; margin: 4px 0;"></div>', unsafe_allow_html=True)
    else:
        st.info("조회된 데이터가 없습니다.")

# ==================== 페이지 4: 접수 결과 등록 ====================
def page_result_register(user, role, branch_id):
    st.title("🔧 접수 결과 등록")
    
    # 테이블 스타일링 CSS
    st.markdown("""
        <style>
        .result-table td {
            padding: 10px 8px;
            text-align: center;
            border: 1px solid #e0e0e0;
        }
        .result-table tbody tr:hover {
            background-color: #f8f9fa;
        }
        </style>
    """, unsafe_allow_html=True)
    
    cols_search = st.columns([3, 1])
    search_keyword = cols_search[0].text_input("🔎 검색 (고객명/전화번호)", placeholder="이름 또는 전화번호 입력")
    per_page = cols_search[1].number_input("표시 건수", min_value=10, max_value=100, value=20, step=10)

    where_branch = "" if role == '관리자' else f"AND branch_id = {branch_id}"
    search_clause, params = "", []
    if search_keyword:
        search_clause = "AND (customer_name LIKE ? OR phone LIKE ?)"
        params = [f"%{search_keyword}%", f"%{search_keyword}%"]

    pending_df = run_query(f"""
        SELECT id, reception_number, customer_name, phone, model_code, symptom_code, symptom_description, 
               branch_name, registrant_name, payment_type, request_date
        FROM as_reception
        WHERE status IN ('접수', '완료') {where_branch} {search_clause}
        ORDER BY request_date ASC
        LIMIT ?
    """, tuple(params + [per_page]), to_df=True)

    st.caption(f"총 {len(pending_df)}건 표시")
    
    if not pending_df.empty:
        excel_data = download_excel(pending_df)
        st.download_button(
            "📥 엑셀 다운로드",
            data=excel_data,
            file_name=f"미처리접수_{date.today()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        # 헤더
        header_cols = st.columns([0.8, 1, 1.2, 1, 1, 2.2, 1, 1, 1, 0.9, 0.6])
        headers = ["접수번호", "고객명", "전화번호", "모델", "증상코드", "증상 상세", "지점", "등록자", "유무상", "요청일", "처리"]
        for col, name in zip(header_cols, headers):
            col.markdown(f"**{name}**")
        
        st.markdown("---")
        
        # 데이터 행
        for _, row in pending_df.iterrows():
            with st.container():
                cols = st.columns([0.8, 1, 1.2, 1, 1, 2.2, 1, 1, 1, 0.9, 0.6])
                
                cols[0].write(row['reception_number'])
                cols[1].write(row['customer_name'])
                cols[2].write(row['phone'])
                cols[3].write(row['model_code'])
                cols[4].write(row['symptom_code'])
                
                # 증상 상세 - 긴 텍스트 처리
                symptom_desc = row['symptom_description'] or ""
                if len(symptom_desc) > 25:
                    cols[5].write(symptom_desc[:25] + "...")
                    cols[5].caption(f"💡 {symptom_desc}")
                else:
                    cols[5].write(symptom_desc)
                
                cols[6].write(row['branch_name'])
                cols[7].write(row['registrant_name'] or "-")
                cols[8].write(row['payment_type'])
                cols[9].write(row['request_date'])
                
                if cols[10].button("🔧", key=f"result_{row['reception_number']}", use_container_width=True):
                    result_registration_dialog(row['reception_number'], user)
                
                # 행 구분선
                st.markdown('<div style="border-bottom: 1px solid #e0e0e0; margin: 4px 0;"></div>', unsafe_allow_html=True)
    else:
        st.info("처리 대기 중인 접수가 없습니다.")

# ==================== 페이지 5: 지점 관리 ====================
def page_branch_manage():
    st.title("🏢 지점 관리")
    tab1, tab2 = st.tabs(["📋 지점 목록", "➕ 지점 추가"])
    with tab1:
        df = run_query("SELECT * FROM branch ORDER BY branch_code", to_df=True)
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.divider()
            st.subheader("✏️ 지점 정보 수정")
            branch_options = dict(zip(df['id'], df['branch_name']))
            selected_branch_id = st.selectbox("수정할 지점", list(branch_options.keys()),
                                              format_func=lambda x: branch_options[x])
            edit_row = df[df['id'] == selected_branch_id].iloc[0]
            with st.form("edit_branch_form"):
                cols = st.columns(3)
                e_code = cols[0].text_input("지점코드", edit_row.get('branch_code') or "")
                e_name = cols[1].text_input("지점명", edit_row.get('branch_name') or "")
                e_manager = cols[2].text_input("담당자", edit_row.get('manager') or "")
                cols2 = st.columns(3)
                e_phone = cols2[0].text_input("연락처", edit_row.get('phone') or "")
                e_region = cols2[1].text_input("지역", edit_row.get('region') or "")
                e_billing = cols2[2].selectbox("세금 유형", ["세금계산서", "현금영수증"],
                                               index=0 if (edit_row.get('billing_type')=="세금계산서") else 1)
                e_address = st.text_input("주소", edit_row.get('address') or "")
                if st.form_submit_button("💾 수정 저장"):
                    run_query("""
                        UPDATE branch 
                        SET branch_code=?, branch_name=?, manager=?, phone=?, region=?, address=?, billing_type=?
                        WHERE id=?
                    """, (e_code, e_name, e_manager, e_phone, e_region, e_address, e_billing, selected_branch_id))
                    st.success("✅ 지점 정보가 수정되었습니다.")
                    st.rerun()
        else:
            st.info("지점 데이터가 없습니다.")
    with tab2:
        with st.form("add_branch_form"):
            cols = st.columns(3)
            branch_code = cols[0].text_input("지점코드*", placeholder="B001")
            branch_name = cols[1].text_input("지점명*", placeholder="서울지점")
            manager = cols[2].text_input("담당자", placeholder="김담당")
            cols2 = st.columns(3)
            phone = cols2[0].text_input("연락처", placeholder="02-1234-5678")
            region = cols2[1].text_input("지역", placeholder="서울/경기")
            billing_type = cols2[2].selectbox("세금 유형*", ["세금계산서", "현금영수증"])
            address = st.text_input("주소")
            st.info("💡 세금계산서: 인건비에 부가세 10% 자동 가산 | 현금영수증: 인건비 그대로")
            if st.form_submit_button("✅ 지점 추가"):
                if branch_code and branch_name:
                    run_query("""
                        INSERT INTO branch (branch_code, branch_name, manager, phone, address, region, billing_type)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (branch_code, branch_name, manager, phone, address, region, billing_type))
                    st.success("✅ 지점이 추가되었습니다.")
                    st.rerun()
                else:
                    st.error("❌ 필수 항목을 입력하세요.")

# ==================== 페이지 6: 재고/입출고 관리 ====================
def page_inventory_manage(user, role, branch_id):
    st.title("📦 재고/입출고 관리")
    if role == '관리자':
        branches = run_query("SELECT id, branch_name FROM branch", to_df=True)
        branch_options = dict(zip(branches['id'], branches['branch_name'])) if not branches.empty else {}
        if not branch_options:
            st.warning("지점 데이터가 없습니다. 먼저 지점을 추가하세요.")
            return
        selected_branch = st.selectbox("지점 선택", list(branch_options.keys()),
                                       format_func=lambda x: branch_options.get(x, str(x)))
    else:
        selected_branch = branch_id
        st.info(f"현재 지점: {user.get('branch_name', '미지정')}")

    tab1, tab2, tab3 = st.tabs(["📋 재고 현황", "📥 입고", "📤 출고"])

    # 재고 현황
    with tab1:
        stock = run_query("SELECT material_code, material_name, quantity FROM inventory WHERE branch_id=? ORDER BY material_code",
                          (selected_branch,), to_df=True)
        if stock.empty:
            st.info("재고 데이터가 없습니다.")
        else:
            st.dataframe(stock, use_container_width=True, hide_index=True)
            low = stock[stock['quantity'].fillna(0) < 5]
            if not low.empty:
                st.warning(f"⚠️ 재고 부족 품목: {len(low)}개")

    # 입고
    with tab2:
        mats = run_query("SELECT material_code, material_name FROM material_code ORDER BY material_code", to_df=True)
        if mats.empty:
            st.info("자재 코드가 없습니다. '자재 코드 관리'에서 먼저 등록하세요.")
        else:
            opt = dict(zip(mats['material_code'], mats['material_name']))
            with st.form("inbound_form"):
                code = st.selectbox("자재 선택", list(opt.keys()), format_func=lambda x: opt.get(x, x), key="in_mat")
                qty  = st.number_input("입고 수량", min_value=1, value=10, step=1, key="in_qty")
                submit = st.form_submit_button("✅ 입고 처리")
            if submit:
                current = run_query("SELECT quantity FROM inventory WHERE branch_id=? AND material_code=?",
                                    (selected_branch, code), fetch_one=True)
                before = int(current[0]) if current else 0
                after  = before + int(qty)
                if current:
                    run_query("UPDATE inventory SET quantity=? WHERE branch_id=? AND material_code=?",
                              (after, selected_branch, code))
                else:
                    run_query("INSERT INTO inventory (branch_id, material_code, material_name, quantity) VALUES (?,?,?,?)",
                              (selected_branch, code, opt.get(code, ""), after))
                run_query("""INSERT INTO inventory_log (branch_id, material_code, material_name, type, quantity, before_qty, after_qty, user_id)
                             VALUES (?, ?, ?, '입고', ?, ?, ?, ?)""",
                          (selected_branch, code, opt.get(code, ""), int(qty), before, after, user['id']))
                st.success(f"✅ {qty}개 입고 완료"); st.rerun()

    # 출고
    with tab3:
        stock = run_query("SELECT material_code, material_name, quantity FROM inventory WHERE branch_id=?",
                          (selected_branch,), to_df=True)
        if stock.empty:
            st.info("출고할 재고가 없습니다.")
        else:
            opt = dict(zip(stock['material_code'], stock['material_name']))
            with st.form("outbound_form"):
                code = st.selectbox("자재 선택", list(opt.keys()), format_func=lambda x: opt.get(x, x), key="out_mat")
                current_qty = int(stock.set_index('material_code').loc[code]['quantity'])
                qty = st.number_input("출고 수량", min_value=1, max_value=max(1, current_qty), value=1, step=1, key="out_qty")
                submit = st.form_submit_button("✅ 출고 처리")
            if submit:
                if current_qty < qty:
                    st.error("❌ 재고 부족")
                else:
                    after = current_qty - int(qty)
                    run_query("UPDATE inventory SET quantity=? WHERE branch_id=? AND material_code=?",
                              (after, selected_branch, code))
                    run_query("""INSERT INTO inventory_log (branch_id, material_code, material_name, type, quantity, before_qty, after_qty, user_id)
                                 VALUES (?, ?, ?, '출고', ?, ?, ?, ?)""",
                              (selected_branch, code, opt.get(code, ""), int(qty), current_qty, after, user['id']))
                    st.success(f"✅ {qty}개 출고 완료"); st.rerun()

# ==================== 페이지 7: 자재 코드 관리 (오류 수정) ====================
def page_material_code_manage():
    st.title("🏷️ 자재 코드 관리")

    tab1, tab2 = st.tabs(["📋 자재 목록", "➕ 자재 추가/수정"])

    # --- 자재 목록 (오류 수정: st.table 사용) ---
    with tab1:
        materials = run_query("""
            SELECT 
                COALESCE(material_code, '') as material_code,
                COALESCE(material_name, '') as material_name,
                COALESCE(unit_price, 0) as unit_price
            FROM material_code 
            ORDER BY material_code
        """, to_df=True)
        
        if materials.empty:
            st.info("등록된 자재가 없습니다. 우측 탭에서 추가하세요.")
        else:
            # st.table() 사용 (정적 테이블로 무한 루프 방지)
            materials.columns = ['자재코드', '자재명', '단가(원)']
            st.table(materials)

    # --- 자재 추가/수정 ---
    with tab2:
        with st.form("material_form", clear_on_submit=False):
            c = st.columns(3)
            code  = (c[0].text_input("자재코드*", placeholder="예: 00027")).strip()
            name  = (c[1].text_input("자재명*",  placeholder="예: K100 인바디")).strip()
            price = c[2].number_input("단가(원)", min_value=0, value=0, step=1000)

            save = st.form_submit_button("✅ 저장", use_container_width=True)
            if save:
                if not code or not name:
                    st.error("자재코드/자재명은 필수입니다.")
                else:
                    exists = run_query("SELECT id FROM material_code WHERE material_code=?", (code,), fetch_one=True)
                    if exists:
                        run_query("UPDATE material_code SET material_name=?, unit_price=? WHERE material_code=?",
                                  (name, int(price), code))
                        st.success("✅ 자재 정보가 수정되었습니다.")
                    else:
                        run_query("INSERT INTO material_code (material_code, material_name, unit_price) VALUES (?,?,?)",
                                  (code, name, int(price)))
                        st.success("✅ 자재가 추가되었습니다.")
                    st.rerun()

# ==================== 페이지 8: 인건비 관리 ====================
def page_labor_cost_manage():
    st.title("💰 인건비 관리")
    cols = st.columns([1, 1, 3])
    current_year = date.today().year; current_month = date.today().month
    selected_year  = cols[0].selectbox("년도", range(current_year-2, current_year+2), index=2)
    selected_month = cols[1].selectbox("월", range(1,13), index=current_month-1)
    ym = f"{selected_year}-{selected_month:02d}"
    from calendar import monthrange
    last_day = monthrange(selected_year, selected_month)[1]
    start_date, end_date = f"{ym}-01", f"{ym}-{last_day}"
    st.info(f"📅 조회 기간: {start_date} ~ {end_date} (검수완료 기준)")

    df = run_query("""
        SELECT ar.branch_id, ar.branch_name, b.billing_type,
               COUNT(DISTINCT ar.id) AS job_count,
               SUM(COALESCE(asr.labor_cost,0)) AS total_labor_cost,
               CASE WHEN b.billing_type='세금계산서' THEN SUM(COALESCE(asr.labor_cost,0))*1.1
                    ELSE SUM(COALESCE(asr.labor_cost,0)) END AS final_amount
        FROM as_reception ar
        LEFT JOIN as_result asr ON ar.id = asr.reception_id
        LEFT JOIN branch b ON ar.branch_id = b.id
        WHERE ar.status='검수완료' AND ar.complete_date>=? AND ar.complete_date<=?
        GROUP BY ar.branch_id, ar.branch_name, b.billing_type
        ORDER BY ar.branch_name
    """, (start_date, end_date), to_df=True)

    if not df.empty:
        disp = df.copy()
        disp['total_labor_cost'] = disp['total_labor_cost'].apply(lambda x: f"{x:,.0f}원")
        disp['final_amount']     = disp['final_amount'].apply(lambda x: f"{x:,.0f}원")
        disp = disp[['branch_name','billing_type','job_count','total_labor_cost','final_amount']]
        disp.columns = ['지점명','세금유형','작업건수','인건비(공급가)','최종 정산금액']
        st.dataframe(disp, use_container_width=True, hide_index=True)

        st.divider()
        c1,c2,c3 = st.columns(3)
        total_labor = df['total_labor_cost'].sum()
        total_final = df['final_amount'].sum()
        total_vat   = total_final - total_labor
        c1.metric("총 인건비 (공급가)", f"{total_labor:,.0f}원")
        c2.metric("부가세 (10%)",       f"{total_vat:,.0f}원")
        c3.metric("최종 정산 금액",     f"{total_final:,.0f}원", help="세금계산서 지점은 부가세 10% 포함")

        with st.expander("📊 지점별 세부 내역"):
            branch_choices = df[['branch_id','branch_name']].drop_duplicates().sort_values('branch_name')
            sel_branch_name = st.selectbox("지점 선택", branch_choices['branch_name'].tolist())
            sel_branch_id = int(branch_choices.loc[branch_choices['branch_name']==sel_branch_name, 'branch_id'].iloc[0])

            detail_df = run_query("""
                SELECT 
                    ar.reception_number           AS 접수번호,
                    DATE(ar.created_at)           AS 접수일자,
                    ar.complete_date              AS 처리완료일자,
                    DATE(ar.updated_at)           AS 검수일자,
                    ar.customer_name              AS 고객명,
                    COALESCE(asr.labor_cost,0)    AS 인건비,
                    COALESCE(asr.labor_reason,'') AS 인건비사유,
                    ar.symptom_description        AS 증상명
                FROM as_reception ar
                LEFT JOIN as_result asr ON asr.reception_id = ar.id
                WHERE ar.status='검수완료'
                  AND ar.complete_date >= ?
                  AND ar.complete_date <= ?
                  AND ar.branch_id = ?
                ORDER BY ar.complete_date, ar.reception_number
            """, (start_date, end_date, sel_branch_id), to_df=True)

            st.caption(f"총 {len(detail_df)}건")
            if not detail_df.empty:
                st.dataframe(detail_df, use_container_width=True, hide_index=True)
                subtotal = int(detail_df['인건비'].sum())
                st.markdown("**합계**")
                st.write(f"- 인건비 합계(공급가): {subtotal:,}원")
                _bt = df.loc[df['branch_id']==sel_branch_id, 'billing_type'].iloc[0]
                if _bt == '세금계산서':
                    st.write(f"- 부가세 포함: {int(subtotal * 1.1):,}원")
                xlsx = download_excel(detail_df, f"인건비_세부_{sel_branch_name}_{ym}.xlsx")
                st.download_button("📥 선택 지점 세부 내역 다운로드", xlsx,
                                   file_name=f"인건비_세부_{sel_branch_name}_{ym}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            else:
                st.info("해당 기간에 검수완료된 세부 내역이 없습니다.")
    else:
        st.warning(f"⚠️ {ym}에 검수완료된 건이 없습니다.")
        st.info("💡 '검수완료' 상태로 변경된 건만 인건비에 집계됩니다.")

# ==================== 페이지 9: 품질/VOC 통계 (개선) ====================
def page_quality_stats(role, branch_id):
    st.title("📈 품질/VOC 통계")
    
    # as_result 테이블에 quality_checked 컬럼이 있는지 확인
    try:
        test_query = run_query("SELECT quality_checked, quality_symptom_code FROM as_result LIMIT 1", to_df=True)
        use_quality_inspection = True
        st.info("💡 **통계 기준**: 품질팀에서 **'불량'으로 검수 확인된 건**만 집계됩니다. (정상 판정 건은 제외)")
    except:
        # quality_checked 컬럼이 없으면 actual_symptom_code 확인
        try:
            test_query = run_query("SELECT actual_symptom_code FROM as_result LIMIT 1", to_df=True)
            use_quality_inspection = False
            use_actual_symptom = True
            st.warning("⚠️ **통계 기준**: 처리 완료된 건의 실제 현장 증상 기준으로 집계됩니다. (품질 검수 기능을 사용하려면 DB 업데이트가 필요합니다)")
        except:
            use_quality_inspection = False
            use_actual_symptom = False
            st.warning("⚠️ **통계 기준**: 접수 시 증상 기준으로 집계됩니다.")

    with st.expander("🔎 필터 (교집합 조회)", expanded=True):
        st.caption("💡 선택한 조건들의 교집합(AND 조건)으로 데이터를 필터링합니다.")
        
        # 기간 필터
        c1, c2 = st.columns(2)
        date_from = c1.date_input("시작일", value=date.today() - timedelta(days=30))
        date_to   = c2.date_input("종료일", value=date.today())

        # 모델 필터
        model_df = run_query("SELECT DISTINCT model_code FROM as_reception WHERE model_code IS NOT NULL ORDER BY model_code", to_df=True)
        models = ["전체"] + (model_df["model_code"].tolist() if not model_df.empty else [])
        model_sel = st.selectbox("🔧 모델 필터", models, index=0, help="특정 모델만 조회하려면 선택하세요")

        # 증상 필터
        if use_quality_inspection:
            # 품질 검수 증상 기준
            sym_df = run_query("""
                SELECT DISTINCT quality_symptom_code, quality_symptom_description 
                FROM as_result 
                WHERE quality_checked = 1 AND quality_result = '불량' AND quality_symptom_code IS NOT NULL 
                ORDER BY quality_symptom_code
            """, to_df=True)
            if not sym_df.empty:
                sym_options = ["전체"]
                for _, r in sym_df.iterrows():
                    code = r["quality_symptom_code"] or ""
                    desc = r["quality_symptom_description"] or ""
                    sym_options.append(f"{code} - {desc}" if code else desc)
            else:
                sym_options = ["전체"]
        elif use_actual_symptom:
            # 실제 증상 기준
            sym_df = run_query("""
                SELECT DISTINCT actual_symptom_code, actual_symptom_description 
                FROM as_result 
                WHERE actual_symptom_code IS NOT NULL 
                ORDER BY actual_symptom_code
            """, to_df=True)
            if not sym_df.empty:
                sym_options = ["전체"]
                for _, r in sym_df.iterrows():
                    code = r["actual_symptom_code"] or ""
                    desc = r["actual_symptom_description"] or ""
                    sym_options.append(f"{code} - {desc}" if code else desc)
            else:
                sym_options = ["전체"]
        else:
            # 접수 증상 기준
            sym_df = run_query("""
                SELECT DISTINCT symptom_code, symptom_description 
                FROM as_reception 
                WHERE symptom_code IS NOT NULL 
                ORDER BY symptom_code
            """, to_df=True)
            if not sym_df.empty:
                sym_options = ["전체"]
                for _, r in sym_df.iterrows():
                    code = r["symptom_code"] or ""
                    desc = r["symptom_description"] or ""
                    sym_options.append(f"{code} - {desc}" if code else desc)
            else:
                sym_options = ["전체"]
        
        sym_sel = st.selectbox("🩺 증상 필터", sym_options, index=0, help="특정 증상만 조회하려면 선택하세요")

        # 선택된 필터 요약 표시
        active_filters = []
        if model_sel != "전체":
            active_filters.append(f"모델: {model_sel}")
        if sym_sel != "전체":
            active_filters.append(f"증상: {sym_sel}")
        if active_filters:
            st.info(f"🔍 활성화된 필터: {' + '.join(active_filters)}")
        else:
            st.info("🔍 모든 데이터 조회 중 (필터 없음)")

    # WHERE 절 구성 (교집합)
    if use_quality_inspection:
        # 품질 검수 기준
        where = ["ar.request_date >= ?", "ar.request_date <= ?", "asr.quality_checked = 1", "asr.quality_result = '불량'"]
        params = [str(date_from), str(date_to)]
        
        if model_sel != "전체":
            where.append("ar.model_code = ?")
            params.append(model_sel)
        
        if sym_sel != "전체":
            sym_code = sym_sel.split(" - ")[0] if " - " in sym_sel else sym_sel
            where.append("asr.quality_symptom_code = ?")
            params.append(sym_code)

        where_sql = "WHERE " + " AND ".join(where)
        
        df = run_query(f"""
            SELECT 
                ar.model_code, 
                asr.quality_symptom_code as symptom_code, 
                asr.quality_symptom_description as symptom_description, 
                DATE(ar.request_date) AS req_date,
                ar.reception_number,
                ar.customer_name
            FROM as_reception ar
            INNER JOIN as_result asr ON ar.id = asr.reception_id
            {where_sql}
        """, tuple(params), to_df=True)
    elif use_actual_symptom:
        # 실제 증상 기준
        where = ["ar.request_date >= ?", "ar.request_date <= ?", "asr.id IS NOT NULL"]
        params = [str(date_from), str(date_to)]
        
        if model_sel != "전체":
            where.append("ar.model_code = ?")
            params.append(model_sel)
        
        if sym_sel != "전체":
            sym_code = sym_sel.split(" - ")[0] if " - " in sym_sel else sym_sel
            where.append("asr.actual_symptom_code = ?")
            params.append(sym_code)

        where_sql = "WHERE " + " AND ".join(where)
        
        df = run_query(f"""
            SELECT 
                ar.model_code, 
                asr.actual_symptom_code as symptom_code, 
                asr.actual_symptom_description as symptom_description, 
                DATE(ar.request_date) AS req_date,
                ar.reception_number,
                ar.customer_name
            FROM as_reception ar
            INNER JOIN as_result asr ON ar.id = asr.reception_id
            {where_sql}
        """, tuple(params), to_df=True)
    else:
        # 접수 증상 기준
        where = ["request_date >= ?", "request_date <= ?"]
        params = [str(date_from), str(date_to)]
        
        if model_sel != "전체":
            where.append("model_code = ?")
            params.append(model_sel)
        
        if sym_sel != "전체":
            sym_code = sym_sel.split(" - ")[0] if " - " in sym_sel else sym_sel
            where.append("symptom_code = ?")
            params.append(sym_code)

        where_sql = "WHERE " + " AND ".join(where)
        
        df = run_query(f"""
            SELECT 
                model_code, 
                symptom_code, 
                symptom_description, 
                DATE(request_date) AS req_date,
                reception_number,
                customer_name
            FROM as_reception
            {where_sql}
        """, tuple(params), to_df=True)

    if df.empty:
        st.warning("⚠️ 선택한 조건에 해당하는 데이터가 없습니다.")
        if use_quality_inspection:
            st.info("💡 품질팀에서 '불량'으로 검수 확인된 건만 통계에 포함됩니다. 다른 기간이나 필터를 선택해 보세요.")
        elif use_actual_symptom:
            st.info("💡 처리 완료된 건만 통계에 포함됩니다. 다른 기간이나 필터를 선택해 보세요.")
        else:
            st.info("💡 다른 기간이나 필터를 선택해 보세요.")
        return

    # 총 건수 표시
    if use_quality_inspection:
        result_text = "품질 검수(불량) 데이터가"
    elif use_actual_symptom:
        result_text = "처리 완료 데이터가"
    else:
        result_text = "접수 데이터가"
    st.success(f"📊 총 {len(df):,}건의 {result_text} 조회되었습니다.")
    st.divider()

    # 탭으로 구분
    tab1, tab2, tab3 = st.tabs(["📱 모델별 통계", "🩺 증상별 통계", "📅 기간별 추이"])

    with tab1:
        st.subheader("📱 모델별 건수")
        model_count = df.groupby("model_code").size().reset_index(name="건수")
        model_count = model_count.sort_values("건수", ascending=False)
        
        col1, col2 = st.columns([1, 2])
        with col1:
            total = model_count["건수"].sum()
            model_count_display = model_count.copy()
            model_count_display["비율(%)"] = (model_count["건수"] / total * 100).round(1)
            st.dataframe(model_count_display, use_container_width=True, hide_index=True)
            st.caption(f"총 {len(model_count)}개 모델")
        
        with col2:
            try:
                st.bar_chart(model_count.set_index("model_code")["건수"])
            except Exception as e:
                st.error(f"차트 생성 오류: {e}")

    with tab2:
        if use_quality_inspection:
            symptom_label = "🩺 증상별 건수 (품질 검수 결과)"
        elif use_actual_symptom:
            symptom_label = "🩺 증상별 건수 (실제 현장 증상)"
        else:
            symptom_label = "🩺 증상별 건수 (접수 시 증상)"
        st.subheader(symptom_label)
        
        sym_count = df.groupby(["symptom_code","symptom_description"]).size().reset_index(name="건수")
        sym_count["증상"] = sym_count.apply(lambda r: f"{r['symptom_code']} - {r['symptom_description']}", axis=1)
        sym_count = sym_count[["증상","건수"]].sort_values("건수", ascending=False)
        
        col1, col2 = st.columns([1, 2])
        with col1:
            st.dataframe(sym_count, use_container_width=True, hide_index=True)
            st.caption(f"총 {len(sym_count)}개 증상 유형")
        
        with col2:
            try:
                top_sym = sym_count.head(10)
                st.bar_chart(top_sym.set_index("증상")["건수"])
                if len(sym_count) > 10:
                    st.caption("※ 상위 10개 증상만 표시됩니다.")
            except Exception as e:
                st.error(f"차트 생성 오류: {e}")

    with tab3:
        st.subheader("📅 기간별 추이 (일별)")
        daily = df.groupby("req_date").size().reset_index(name="건수")
        daily = daily.sort_values("req_date")
        
        col1, col2 = st.columns([1, 2])
        with col1:
            st.dataframe(daily, use_container_width=True, hide_index=True)
            avg_daily = daily["건수"].mean()
            st.metric("일평균 건수", f"{avg_daily:.1f}건")
        
        with col2:
            try:
                st.line_chart(daily.set_index("req_date")["건수"])
            except Exception as e:
                st.error(f"차트 생성 오류: {e}")

    # 엑셀 다운로드
    st.divider()
    excel_data = download_excel(df)
    st.download_button(
        "📥 필터링된 데이터 엑셀 다운로드",
        data=excel_data,
        file_name=f"품질통계_{date.today()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# ==================== 페이지 10: 사용자 관리 ====================
def page_user_manage():
    st.title("👤 사용자 관리")
    
    st.info("💡 **권한 안내**\n- **관리자**: 모든 메뉴 접근 가능 (지점관리, 자재코드, 인건비, 사용자관리 포함)\n- **사용자**: 기본 업무 메뉴만 접근 가능")
    
    tab1, tab2 = st.tabs(["📋 사용자 목록", "➕ 사용자 추가"])

    with tab1:
        df = run_query("""
            SELECT u.id, u.username, u.name, u.role, b.branch_name, u.phone, u.is_active, u.created_at
            FROM users u
            LEFT JOIN branch b ON u.branch_id = b.id
            ORDER BY u.created_at DESC
        """, to_df=True)
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.divider()
            
            # 사용자 수정
            st.subheader("✏️ 사용자 정보 수정")
            cols = st.columns([2, 2, 1])
            user_id = cols[0].number_input("수정할 사용자 ID", min_value=1, step=1, key="edit_user_id")
            
            if user_id:
                user_info = df[df['id'] == user_id]
                if not user_info.empty:
                    with st.form("edit_user_form"):
                        edit_cols = st.columns(2)
                        new_role = edit_cols[0].selectbox("권한 변경", ["관리자", "사용자"], key="edit_role")
                        branches = run_query("SELECT id, branch_name FROM branch", to_df=True)
                        if not branches.empty:
                            branch_opt = {0: "선택안함"}
                            branch_opt.update(dict(zip(branches['id'], branches['branch_name'])))
                            new_branch = edit_cols[1].selectbox("소속 지점 변경", list(branch_opt.keys()), 
                                                                format_func=lambda x: branch_opt[x], key="edit_branch")
                        else:
                            new_branch = 0
                        
                        if st.form_submit_button("✅ 정보 수정"):
                            run_query("UPDATE users SET role=?, branch_id=? WHERE id=?", 
                                     (new_role, new_branch if new_branch > 0 else None, user_id))
                            st.success("✅ 사용자 정보가 수정되었습니다.")
                            st.rerun()
            
            st.divider()
            st.subheader("🔑 비밀번호 초기화")
            cols2 = st.columns([2, 1, 2])
            reset_user_id = cols2[0].number_input("사용자 ID", min_value=1, step=1, key="reset_user_id")
            if cols2[1].button("🔑 초기화 (1234)", use_container_width=True):
                run_query("UPDATE users SET password='1234' WHERE id=?", (reset_user_id,))
                st.success("✅ 비밀번호가 '1234'로 초기화되었습니다.")
        else:
            st.info("등록된 사용자가 없습니다.")

    with tab2:
        with st.form("add_user_form"):
            st.markdown("### 👤 새 사용자 등록")
            username = st.text_input("아이디*", placeholder="user01")
            password = st.text_input("비밀번호*", type="password", placeholder="초기 비밀번호")
            name     = st.text_input("이름*", placeholder="홍길동")
            
            cols = st.columns(2)
            role = cols[0].selectbox("권한*", ["사용자", "관리자"], 
                                    help="사용자: 기본 업무만 / 관리자: 모든 메뉴 접근")
            
            branches = run_query("SELECT id, branch_name FROM branch", to_df=True)
            if not branches.empty:
                opt = {0: "선택안함"}
                opt.update(dict(zip(branches['id'], branches['branch_name'])))
                branch_id = cols[1].selectbox("소속 지점", list(opt.keys()), format_func=lambda x: opt[x])
            else:
                branch_id = 0
                cols[1].warning("⚠️ 지점이 없습니다. 먼저 지점을 추가하세요.")
            
            phone = st.text_input("연락처", placeholder="010-1234-5678")

            if st.form_submit_button("✅ 사용자 추가", use_container_width=True):
                if username and password and name:
                    # 중복 아이디 체크
                    existing = run_query("SELECT id FROM users WHERE username=?", (username,), fetch_one=True)
                    if existing:
                        st.error("❌ 이미 존재하는 아이디입니다.")
                    else:
                        run_query("""
                            INSERT INTO users (username, password, name, role, branch_id, phone)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (username, password, name, role, branch_id if branch_id > 0 else None, phone))
                        st.success(f"✅ {name}({username}) 사용자가 추가되었습니다. (권한: {role})")
                        st.balloons()
                        st.rerun()
                else:
                    st.error("❌ 필수 항목(아이디/비밀번호/이름)을 입력하세요.")

# ==================== 팝업: 검수 결과 등록 ====================
@st.dialog("검수 결과 등록 (품질팀)", width="large")
def quality_inspection_dialog(reception_number, user):
    detail = run_query("SELECT * FROM as_reception WHERE reception_number=?", (reception_number,), to_df=True)
    if detail.empty:
        st.error("해당 접수 내역을 찾을 수 없습니다."); return
    row = detail.iloc[0]

    # 이미 검수된 내용 확인
    result_info = run_query("""
        SELECT * FROM as_result WHERE reception_id=? ORDER BY id DESC LIMIT 1
    """, (int(row['id']),), to_df=True)

    st.markdown("### 📋 접수 정보")
    c1,c2,c3 = st.columns(3)
    c1.info(f"**접수번호**  \n{row['reception_number']}  \n**고객명**  \n{row['customer_name']}  \n**전화**  \n{row['phone']}")
    c2.info(f"**모델**  \n{row['model_code']}  \n**접수 시 증상**  \n{(row['symptom_description'] or '')[:24]}…")
    c3.success(f"**현재 상태**  \n{row['status']}")

    # 기존 처리 결과 표시
    if not result_info.empty:
        st.markdown("---")
        st.markdown("### 🔧 기존 처리 결과 (인건비 정산)")
        result_row = result_info.iloc[0]
        
        # 기존 실제 증상 확인
        if 'actual_symptom_code' in result_row and result_row['actual_symptom_code']:
            st.info(f"**현장 증상**: {result_row['actual_symptom_code']} - {result_row.get('actual_symptom_description', '')}")
        
        st.text_area("처리 내용", result_row['result'] or "", height=80, disabled=True, key="prev_result")
        
        # 이미 검수된 경우 표시
        if result_row.get('quality_checked'):
            st.success(f"✅ 이미 검수 완료됨 - 결과: **{result_row.get('quality_result', '정보없음')}**")
            st.caption(f"검수 일시: {result_row.get('quality_checked_at', '')}")

    # 첨부파일 표시
    apath = (row.get('attachment_path') or "").strip()
    if apath:
        st.markdown("---")
        st.markdown("### 📎 첨부파일")
        if os.path.exists(apath):
            fname = os.path.basename(apath)
            with open(apath, "rb") as f:
                st.download_button("📥 첨부파일 다운로드", f, file_name=fname, use_container_width=True)
            ext = os.path.splitext(apath)[1].lower()
            if ext in [".png",".jpg",".jpeg",".webp",".gif",".bmp"]:
                st.image(apath, caption=fname, use_column_width=True)
            elif ext == ".pdf":
                st.info(f"📄 PDF 파일: {fname}")
        else:
            st.warning(f"⚠️ 첨부파일을 찾을 수 없습니다")
        st.markdown("---")

    # 품질 검수 증상 입력
    st.markdown("### 🔍 품질 검수 결과")
    st.caption("💡 **품질팀에서 불량 자재를 실제로 검수한 결과를 입력하세요.** 정상으로 판단되면 '정상', 실제 불량이면 정확한 증상을 선택하세요.")
    
    # 검수 결과 선택
    cols_quality = st.columns([1, 2])
    quality_result = cols_quality[0].selectbox("검수 결과*", ["불량", "정상", "판단보류"], key="quality_result")
    
    if quality_result == "불량":
        st.info("🔍 불량으로 확인되었습니다. 정확한 불량 증상을 선택하세요.")
        
        symptoms = run_query("SELECT category, code, description FROM symptom_code ORDER BY code", to_df=True)
        if not symptoms.empty:
            def extract_number(cat):
                try: return int(cat.split('.')[0])
                except: return 999
            sorted_categories = sorted(symptoms['category'].unique(), key=extract_number)
        else:
            sorted_categories = []
        
        cols_symptom = st.columns(2)
        # 기본값: 기존 실제 증상 또는 접수 시 증상
        default_cat = None
        if not result_info.empty and 'actual_symptom_category' in result_info.columns:
            default_cat = result_info.iloc[0].get('actual_symptom_category')
        if not default_cat:
            default_cat = row['symptom_category']
        
        if default_cat not in sorted_categories and sorted_categories:
            default_cat = sorted_categories[0]
            
        quality_symptom_cat = cols_symptom[0].selectbox(
            "최종 불량 증상 대분류*", 
            sorted_categories,
            index=sorted_categories.index(default_cat) if default_cat in sorted_categories else 0,
            key="quality_symptom_cat"
        )
        
        filtered_symptoms = symptoms[symptoms['category'] == quality_symptom_cat] if not symptoms.empty else pd.DataFrame()
        symptom_options = dict(zip(filtered_symptoms['code'], filtered_symptoms['description'])) if not filtered_symptoms.empty else {}
        
        if symptom_options:
            default_code = None
            if not result_info.empty and 'actual_symptom_code' in result_info.columns:
                default_code = result_info.iloc[0].get('actual_symptom_code')
            if not default_code or default_code not in symptom_options:
                default_code = list(symptom_options.keys())[0]
                
            quality_symptom_code = cols_symptom[1].selectbox(
                "최종 불량 증상 상세*",
                list(symptom_options.keys()),
                index=list(symptom_options.keys()).index(default_code) if default_code in symptom_options else 0,
                format_func=lambda x: f"{x} - {symptom_options[x]}",
                key="quality_symptom_code"
            )
            quality_symptom_desc = symptom_options.get(quality_symptom_code, "")
        else:
            quality_symptom_code = ""
            quality_symptom_desc = ""
            cols_symptom[1].warning("증상 데이터가 없습니다")
    else:
        # 정상 또는 판단보류
        quality_symptom_cat = None
        quality_symptom_code = None
        quality_symptom_desc = None
        if quality_result == "정상":
            st.success("✅ 정상으로 판단되었습니다. 품질/VOC 통계에서 제외됩니다.")
        else:
            st.warning("⏸️ 판단 보류되었습니다. 추가 검토가 필요합니다.")

    quality_note = st.text_area("검수 메모", height=100, placeholder="검수 과정에서의 특이사항이나 메모를 입력하세요", key="quality_note")

    st.divider()
    st.info("💡 **검수 결과는 품질/VOC 통계에 반영**됩니다. '불량'으로 판단된 건만 통계에 포함됩니다.")
    
    b1,b2,_ = st.columns([1,1,2])
    if b1.button("✅ 검수 완료", type="primary", use_container_width=True):
        try:
            if result_info.empty:
                st.error("❌ 처리 결과가 없습니다. 먼저 '접수 결과 등록'을 완료하세요.")
                return
            
            result_id = result_info.iloc[0]['id']
            
            # 검수 결과 업데이트
            try:
                run_query("""
                    UPDATE as_result 
                    SET quality_checked = 1,
                        quality_result = ?,
                        quality_symptom_category = ?,
                        quality_symptom_code = ?,
                        quality_symptom_description = ?,
                        quality_note = ?,
                        quality_checked_by = ?,
                        quality_checked_at = ?
                    WHERE id = ?
                """, (quality_result, quality_symptom_cat, quality_symptom_code, quality_symptom_desc,
                      quality_note, user['id'], str(date.today()), result_id))
                
                log_audit(user['id'], 'UPDATE', 'as_result', result_id, '', f'quality_check:{quality_result}')
                st.success("✅ 검수 결과가 저장되었습니다!"); st.balloons(); st.rerun()
            except Exception as e:
                st.error(f"❌ 저장 실패: {e}")
                st.info("💡 as_result 테이블에 quality 관련 컬럼이 있는지 확인하세요.")
        except Exception as e:
            st.error(f"❌ 오류 발생: {e}")
    if b2.button("❌ 취소", use_container_width=True):
        st.rerun()

# ==================== 페이지: 검수 결과 ====================
def page_quality_inspection(user, role, branch_id):
    st.title("🔍 검수 결과 (품질팀 전용)")
    st.caption("💡 불량 교체한 자재를 품질팀에서 실제로 검수하여 정상/불량 여부를 판단합니다. **불량으로 확인된 건만 품질/VOC 통계에 반영됩니다.**")
    
    # quality_checked 컬럼 존재 여부 확인
    try:
        test_query = run_query("SELECT quality_checked FROM as_result LIMIT 1", to_df=True)
        has_quality_columns = True
    except:
        has_quality_columns = False
        st.error("⚠️ 검수 기능을 사용하려면 DB 업데이트가 필요합니다.")
        st.info("""
        다음 SQL을 실행하세요:
        ```sql
        ALTER TABLE as_result ADD COLUMN quality_checked INTEGER DEFAULT 0;
        ALTER TABLE as_result ADD COLUMN quality_result TEXT;
        ALTER TABLE as_result ADD COLUMN quality_symptom_category TEXT;
        ALTER TABLE as_result ADD COLUMN quality_symptom_code TEXT;
        ALTER TABLE as_result ADD COLUMN quality_symptom_description TEXT;
        ALTER TABLE as_result ADD COLUMN quality_note TEXT;
        ALTER TABLE as_result ADD COLUMN quality_checked_by INTEGER;
        ALTER TABLE as_result ADD COLUMN quality_checked_at TEXT;
        ```
        """)
        return
    
    # 테이블 스타일링 CSS
    st.markdown("""
        <style>
        .inspection-table td {
            padding: 10px 8px;
            text-align: center;
            border: 1px solid #e0e0e0;
        }
        .inspection-table tbody tr:hover {
            background-color: #f8f9fa;
        }
        </style>
    """, unsafe_allow_html=True)
    
    cols_search = st.columns([3, 1])
    search_keyword = cols_search[0].text_input("🔎 검색 (고객명/전화번호)", placeholder="이름 또는 전화번호 입력")
    per_page = cols_search[1].number_input("표시 건수", min_value=10, max_value=100, value=20, step=10)

    where_branch = "" if role == '관리자' else f"AND ar.branch_id = {branch_id}"
    search_clause, params = "", []
    if search_keyword:
        search_clause = "AND (ar.customer_name LIKE ? OR ar.phone LIKE ?)"
        params = [f"%{search_keyword}%", f"%{search_keyword}%"]

    # 검수완료 상태인 건 조회 (처리 결과가 등록된 건)
    pending_df = run_query(f"""
        SELECT ar.id, ar.reception_number, ar.customer_name, ar.phone, ar.model_code, 
               ar.symptom_code, ar.symptom_description, ar.branch_name, ar.registrant_name, 
               ar.payment_type, ar.request_date, ar.complete_date,
               COALESCE(asr.quality_checked, 0) as quality_checked, 
               asr.quality_result
        FROM as_reception ar
        INNER JOIN as_result asr ON ar.id = asr.reception_id
        WHERE ar.status = '검수완료' {where_branch} {search_clause}
        ORDER BY ar.complete_date DESC, ar.reception_number DESC
        LIMIT ?
    """, tuple(params + [per_page]), to_df=True)

    # 미검수 건수 표시
    if not pending_df.empty:
        unchecked = len(pending_df[pending_df['quality_checked'] != 1])
        checked = len(pending_df[pending_df['quality_checked'] == 1])
        st.caption(f"총 {len(pending_df)}건 표시 | 미검수: **{unchecked}건** | 검수완료: {checked}건")
    else:
        st.caption("총 0건 표시")
    
    if not pending_df.empty:
        excel_data = download_excel(pending_df)
        st.download_button(
            "📥 엑셀 다운로드",
            data=excel_data,
            file_name=f"검수대상_{date.today()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        # 헤더
        header_cols = st.columns([0.8, 1, 1.2, 1, 1, 2, 1, 1, 0.9, 1, 0.7])
        headers = ["접수번호", "고객명", "전화번호", "모델", "증상코드", "증상 상세", "지점", "등록자", "완료일", "검수상태", "검수"]
        for col, name in zip(header_cols, headers):
            col.markdown(f"**{name}**")
        
        st.markdown("---")
        
        # 데이터 행
        for idx, row in pending_df.iterrows():
            with st.container():
                cols = st.columns([0.8, 1, 1.2, 1, 1, 2, 1, 1, 0.9, 1, 0.7])
                
                cols[0].write(row['reception_number'])
                cols[1].write(row['customer_name'])
                cols[2].write(row['phone'])
                cols[3].write(row['model_code'])
                cols[4].write(row['symptom_code'])
                
                # 증상 상세
                symptom_desc = row['symptom_description'] or ""
                if len(symptom_desc) > 20:
                    cols[5].write(symptom_desc[:20] + "...")
                    cols[5].caption(f"💡 {symptom_desc}")
                else:
                    cols[5].write(symptom_desc)
                
                cols[6].write(row['branch_name'])
                cols[7].write(row['registrant_name'] or "-")
                cols[8].write(row['complete_date'])
                
                # 검수 상태
                if row['quality_checked'] == 1:
                    qr = row.get('quality_result', '정보없음')
                    if qr == '불량':
                        cols[9].error(f"✅ {qr}")
                    elif qr == '정상':
                        cols[9].success(f"✅ {qr}")
                    else:
                        cols[9].warning(f"✅ {qr}")
                else:
                    cols[9].warning("미검수")
                
                # 고유한 key 생성 (idx 사용)
                if cols[10].button("🔍", key=f"inspect_{row['id']}_{idx}", use_container_width=True):
                    quality_inspection_dialog(row['reception_number'], user)
                
                # 행 구분선
                st.markdown('<div style="border-bottom: 1px solid #e0e0e0; margin: 4px 0;"></div>', unsafe_allow_html=True)
    else:
        st.info("검수 대상 건이 없습니다. (상태가 '검수완료'인 건만 표시됩니다)")

# ==================== 페이지: 백데이터 조회 ====================
def page_legacy_data(user):
    st.title("📚 백데이터 조회 (이카운트 ERP 이력)")
    st.caption("💡 기존 이카운트 ERP에서 관리하던 AS 접수 이력을 조회할 수 있습니다. 재접수 여부 확인 및 고객 이력 조회용입니다.")
    
    # 파일 업로드
    uploaded_file = st.file_uploader(
        "📁 이카운트 AS 접수 엑셀 파일 업로드", 
        type=['xlsx', 'xls'],
        help="이카운트 ERP에서 다운로드한 AS 접수 조회 파일을 업로드하세요"
    )
    
    if uploaded_file is not None:
        try:
            # 엑셀 파일 읽기 (2행부터 데이터 시작)
            df = pd.read_excel(uploaded_file, skiprows=1)
            
            # 컬럼명 정리 (공백 제거)
            df.columns = df.columns.str.strip()
            
            # 빈 행 제거
            df = df.dropna(how='all')
            
            st.success(f"✅ 파일을 성공적으로 로드했습니다! (총 {len(df)}건)")
            
            # 필터링 영역
            with st.expander("🔎 검색 및 필터", expanded=True):
                cols_filter = st.columns([2, 2, 2, 2])
                
                # 검색어
                search_keyword = cols_filter[0].text_input("통합검색", placeholder="고객명, 연락처, 증상명")
                
                # 모델 필터
                if '모델명' in df.columns:
                    models = ["전체"] + sorted(df['모델명'].dropna().unique().tolist())
                    model_filter = cols_filter[1].selectbox("모델", models)
                else:
                    model_filter = "전체"
                
                # 지점 필터
                if '지점명' in df.columns:
                    branches = ["전체"] + sorted(df['지점명'].dropna().unique().tolist())
                    branch_filter = cols_filter[2].selectbox("지점", branches)
                else:
                    branch_filter = "전체"
                
                # 진행상태 필터
                if '진행상태' in df.columns:
                    statuses = ["전체"] + sorted(df['진행상태'].dropna().unique().tolist())
                    status_filter = cols_filter[3].selectbox("진행상태", statuses)
                else:
                    status_filter = "전체"
            
            # 필터 적용
            filtered_df = df.copy()
            
            # 검색어 필터
            if search_keyword:
                search_cols = ['고객명', '연락처', '증상명', '상세내역']
                mask = pd.Series([False] * len(filtered_df))
                for col in search_cols:
                    if col in filtered_df.columns:
                        mask |= filtered_df[col].astype(str).str.contains(search_keyword, case=False, na=False)
                filtered_df = filtered_df[mask]
            
            # 모델 필터
            if model_filter != "전체" and '모델명' in filtered_df.columns:
                filtered_df = filtered_df[filtered_df['모델명'] == model_filter]
            
            # 지점 필터
            if branch_filter != "전체" and '지점명' in filtered_df.columns:
                filtered_df = filtered_df[filtered_df['지점명'] == branch_filter]
            
            # 진행상태 필터
            if status_filter != "전체" and '진행상태' in filtered_df.columns:
                filtered_df = filtered_df[filtered_df['진행상태'] == status_filter]
            
            # 결과 표시
            st.divider()
            col1, col2 = st.columns([3, 1])
            col1.markdown(f"### 📋 조회 결과: **{len(filtered_df)}건**")
            
            # 엑셀 다운로드
            if not filtered_df.empty:
                excel_data = download_excel(filtered_df, "백데이터_필터링.xlsx")
                col2.download_button(
                    "📥 필터링된 데이터 다운로드",
                    data=excel_data,
                    file_name=f"백데이터_필터링_{date.today()}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            
            if not filtered_df.empty:
                # 데이터 표시 (페이지네이션)
                page = st.number_input("페이지", min_value=1, value=1, step=1, key="legacy_page")
                per_page = st.selectbox("페이지당 표시", [20, 50, 100, 200], index=0, key="legacy_per_page")
                
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                page_df = filtered_df.iloc[start_idx:end_idx]
                
                total_pages = (len(filtered_df) + per_page - 1) // per_page
                st.caption(f"📄 페이지 {page} / {total_pages} (전체 {len(filtered_df)}건)")
                
                # 컬럼 순서 및 표시 설정
                display_columns = ['일자-No.', '모델명', '고객명', '연락처', '증상명', '지점명', '담당자명', '상세내역', '진행상태', '비용', '완료일자']
                display_columns = [col for col in display_columns if col in page_df.columns]
                
                if display_columns:
                    display_df = page_df[display_columns].copy().fillna('')
                    st.dataframe(display_df, use_container_width=True, hide_index=True, height=600)
                else:
                    st.dataframe(page_df.fillna(''), use_container_width=True, hide_index=True, height=600)
                
                # 통계 정보
                st.divider()
                st.markdown("### 📊 통계 정보")
                stat_cols = st.columns(4)
                
                if '진행상태' in filtered_df.columns:
                    status_counts = filtered_df['진행상태'].value_counts()
                    with stat_cols[0]:
                        st.markdown("**진행상태별**")
                        for status, count in status_counts.items():
                            st.write(f"- {status}: {count}건")
                
                if '모델명' in filtered_df.columns:
                    model_counts = filtered_df['모델명'].value_counts().head(5)
                    with stat_cols[1]:
                        st.markdown("**모델별 (상위5)**")
                        for model, count in model_counts.items():
                            st.write(f"- {model}: {count}건")
                
                if '지점명' in filtered_df.columns:
                    branch_counts = filtered_df['지점명'].value_counts().head(5)
                    with stat_cols[2]:
                        st.markdown("**지점별 (상위5)**")
                        for branch, count in branch_counts.items():
                            st.write(f"- {branch}: {count}건")
                
                if '증상명' in filtered_df.columns:
                    symptom_counts = filtered_df['증상명'].value_counts().head(5)
                    with stat_cols[3]:
                        st.markdown("**증상별 (상위5)**")
                        for symptom, count in symptom_counts.items():
                            symptom_short = str(symptom)[:20] + "..." if len(str(symptom)) > 20 else symptom
                            st.write(f"- {symptom_short}: {count}건")
            else:
                st.info("필터 조건에 맞는 데이터가 없습니다.")
                
        except Exception as e:
            st.error(f"❌ 파일 읽기 오류: {e}")
            st.info("💡 올바른 이카운트 AS 접수 조회 엑셀 파일인지 확인하세요.")
    else:
        st.info("👆 엑셀 파일을 업로드하면 데이터를 조회할 수 있습니다.")
        st.markdown("""
        ### 📝 사용 방법
        1. 이카운트 ERP에서 **AS 접수 조회** 엑셀 파일 다운로드
        2. 위 파일 업로더에서 엑셀 파일 선택
        3. 검색 및 필터를 사용하여 원하는 데이터 조회
        4. 필요시 필터링된 데이터를 엑셀로 다운로드
        
        ### 💡 활용 사례
        - ✅ **재접수 확인**: 고객 전화번호로 검색하여 이전 AS 이력 확인
        - ✅ **고객 이력 조회**: 같은 증상으로 반복 접수되는지 확인
        - ✅ **통계 분석**: 모델별/지점별/증상별 이력 분석
        
        ### 📊 지원 기능
        - ✅ 통합검색 (고객명, 연락처, 증상명, 상세내역)
        - ✅ 모델/지점/진행상태 필터링
        - ✅ 페이지네이션 (20/50/100/200건씩 보기)
        - ✅ 통계 정보 (진행상태별, 모델별, 지점별, 증상별)
        - ✅ 엑셀 다운로드
        """)
def main():
    st.set_page_config(page_title="도어락 AS 관리", page_icon="🔧", layout="wide")
    init_session_state()
    if not st.session_state.logged_in:
        login_page()
    else:
        main_app()

if __name__ == "__main__":
    main()