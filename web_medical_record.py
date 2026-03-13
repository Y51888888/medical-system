# 导入核心依赖
from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import os
from werkzeug.security import generate_password_hash, check_password_hash

# 导入PDF生成依赖
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import inch

# 初始化Flask应用
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///medical_records.db'  # SQLite数据库
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # 关闭不必要的警告
app.config['SECRET_KEY'] = 'medical_record_system_2026'  # 会话加密密钥（可自定义）
app.config['JSON_AS_ASCII'] = False  # 支持中文JSON返回

# 初始化数据库
db = SQLAlchemy(app)

# 初始化登录管理器
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # 未登录时跳转登录页
login_manager.login_message = '请先登录后再操作！'
login_manager.login_message_category = 'warning'

# ====================== 数据库模型 ======================
# 1. 用户模型（登录用）
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, comment='用户名')
    password_hash = db.Column(db.String(200), nullable=False, comment='加密密码')

    # 密码加密方法
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    # 密码验证方法
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# 2. 病历模型（核心业务）
class MedicalRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_name = db.Column(db.String(50), nullable=False, comment='患者姓名')
    gender = db.Column(db.String(10), nullable=False, comment='性别')
    age = db.Column(db.Integer, nullable=False, comment='年龄')
    phone = db.Column(db.String(20), comment='联系电话')
    visit_time = db.Column(db.DateTime, nullable=False, comment='就诊时间')
    chief_complaint = db.Column(db.Text, nullable=False, comment='主诉')
    present_history = db.Column(db.Text, nullable=False, comment='现病史')
    past_history = db.Column(db.Text, comment='既往史')
    allergy_history = db.Column(db.Text, comment='过敏史')
    personal_history = db.Column(db.Text, comment='个人史')
    family_history = db.Column(db.Text, comment='家族史')
    physical_examination = db.Column(db.Text, nullable=False, comment='体格检查')
    tcmm_diagnosis = db.Column(db.String(100), nullable=False, comment='中医诊断')
    syndrome_type = db.Column(db.String(100), nullable=False, comment='证型')
    treatment_method = db.Column(db.Text, nullable=False, comment='治法方药')
    doctor = db.Column(db.String(50), nullable=False, comment='接诊医生')
    create_time = db.Column(db.DateTime, default=datetime.now, comment='创建时间')

# ====================== 登录相关回调 ======================
@login_manager.user_loader
def load_user(user_id):
    """根据用户ID加载用户"""
    return User.query.get(int(user_id))

# ====================== 路由定义 ======================
# 1. 登录页面
@app.route('/login', methods=['GET', 'POST'])
def login():
    """用户登录"""
    if current_user.is_authenticated:  # 如果已登录，直接跳首页
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('用户名和密码不能为空！', 'danger')
            return redirect(url_for('login'))
        
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash('用户名或密码错误！', 'danger')
            return redirect(url_for('login'))
        
        # 登录用户
        login_user(user)
        flash('登录成功！', 'success')
        return redirect(url_for('index'))
    
    return render_template('login.html')

# 2. 登出
@app.route('/logout')
@login_required
def logout():
    """用户登出"""
    logout_user()
    flash('已成功登出！', 'success')
    return redirect(url_for('login'))

# 3. 首页（病历列表）
@app.route('/')
def index():
    """首页：显示所有病历列表"""
    records = MedicalRecord.query.order_by(MedicalRecord.create_time.desc()).all()
    return render_template('index.html', records=records)

# 4. 添加病历
@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_record():
    """添加新病历"""
    if request.method == 'POST':
        try:
            # 接收表单数据并转换类型
            visit_time_str = request.form.get('visit_time')
            visit_time = datetime.strptime(visit_time_str, '%Y-%m-%dT%H:%M')
            
            # 创建病历对象
            new_record = MedicalRecord(
                patient_name=request.form.get('patient_name'),
                gender=request.form.get('gender'),
                age=int(request.form.get('age')),
                phone=request.form.get('phone'),
                visit_time=visit_time,
                chief_complaint=request.form.get('chief_complaint'),
                present_history=request.form.get('present_history'),
                past_history=request.form.get('past_history'),
                allergy_history=request.form.get('allergy_history'),
                personal_history=request.form.get('personal_history'),
                family_history=request.form.get('family_history'),
                physical_examination=request.form.get('physical_examination'),
                tcmm_diagnosis=request.form.get('tcmm_diagnosis'),
                syndrome_type=request.form.get('syndrome_type'),
                treatment_method=request.form.get('treatment_method'),
                doctor=request.form.get('doctor')
            )
            
            # 保存到数据库
            db.session.add(new_record)
            db.session.commit()
            flash('电子病历添加成功！', 'success')
            return redirect(url_for('index'))
        
        except Exception as e:
            db.session.rollback()  # 出错回滚
            flash(f'添加失败：{str(e)}', 'danger')
            return redirect(url_for('add_record'))
    
    return render_template('add_record.html')

# 5. 导出PDF
@app.route('/export/<int:record_id>')
@login_required
def export_pdf(record_id):
    """导出病历为PDF"""
    # 获取病历数据
    record = MedicalRecord.query.get_or_404(record_id)
    
    # 创建PDF保存目录
    pdf_dir = os.path.join(app.root_path, 'static', 'pdfs')
    os.makedirs(pdf_dir, exist_ok=True)
    
    # 生成安全的文件名（避免特殊字符）
    safe_name = record.patient_name.replace('/', '_').replace('\\', '_').replace(':', '_')
    pdf_filename = f"病历_{safe_name}_{record_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
    pdf_path = os.path.join(pdf_dir, pdf_filename)
    
    # 配置PDF样式（支持中文）
    try:
        # 注册Windows宋体（无需额外下载）
        font_path = 'C:/Windows/Fonts/simsun.ttc'
        pdfmetrics.registerFont(TTFont('SimSun', font_path))
        
        # 定义中文样式
        title_style = ParagraphStyle(
            name='Title',
            fontName='SimSun',
            fontSize=18,
            alignment=1,  # 居中
            leading=24,
            spaceAfter=30
        )
        
        normal_style = ParagraphStyle(
            name='Normal',
            fontName='SimSun',
            fontSize=12,
            leading=20,
            spaceAfter=10
        )
        
    except Exception as e:
        # 兼容无宋体的情况，使用默认样式
        flash(f'中文字体加载失败，PDF可能显示异常：{str(e)}', 'warning')
        styles = getSampleStyleSheet()
        title_style = styles['Heading1']
        normal_style = styles['Normal']
    
    # 构建PDF内容
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=inch,
        rightMargin=inch,
        topMargin=inch,
        bottomMargin=inch
    )
    
    content = []
    # 标题
    content.append(Paragraph('电子病历单', title_style))
    
    # 基础信息
    content.append(Paragraph(f'患者姓名：{record.patient_name or "未填写"}', normal_style))
    content.append(Paragraph(f'性别：{record.gender or "未填写"} | 年龄：{record.age or "未填写"}岁', normal_style))
    content.append(Paragraph(f'联系电话：{record.phone or "未填写"}', normal_style))
    content.append(Paragraph(f'就诊时间：{record.visit_time.strftime("%Y-%m-%d %H:%M") if record.visit_time else "未填写"}', normal_style))
    content.append(Spacer(1, 20))
    
    # 病历核心信息
    content.append(Paragraph(f'主诉：{record.chief_complaint or "未填写"}', normal_style))
    content.append(Paragraph(f'现病史：{record.present_history or "未填写"}', normal_style))
    content.append(Paragraph(f'既往史：{record.past_history or "未填写"}', normal_style))
    content.append(Paragraph(f'过敏史：{record.allergy_history or "未填写"}', normal_style))
    content.append(Paragraph(f'个人史：{record.personal_history or "未填写"}', normal_style))
    content.append(Paragraph(f'家族史：{record.personal_history or "未填写"}', normal_style))
    content.append(Spacer(1, 20))
    
    # 中医相关
    content.append(Paragraph(f'体格检查：{record.physical_examination or "未填写"}', normal_style))
    content.append(Paragraph(f'中医诊断：{record.tcmm_diagnosis or "未填写"}', normal_style))
    content.append(Paragraph(f'证型：{record.syndrome_type or "未填写"}', normal_style))
    content.append(Paragraph(f'治法方药：{record.treatment_method or "未填写"}', normal_style))
    content.append(Spacer(1, 20))
    
    # 其他信息
    content.append(Paragraph(f'接诊医生：{record.doctor or "未填写"}', normal_style))
    content.append(Paragraph(f'创建时间：{record.create_time.strftime("%Y-%m-%d %H:%M") if record.create_time else "未填写"}', normal_style))
    
    # 生成PDF
    doc.build(content)
    
    # 返回PDF文件供下载
    return send_file(
        pdf_path,
        as_attachment=True,
        download_name=pdf_filename,
        mimetype='application/pdf'
    )

# ====================== 初始化数据 ======================
def init_data():
    """初始化测试用户（首次运行时执行）"""
    with app.app_context():
        # 创建所有数据表
        db.create_all()
        
        # 检查是否有默认管理员用户，没有则创建
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin')
            admin.set_password('123456')  # 默认密码：123456
            db.session.add(admin)
            db.session.commit()
            print("默认管理员创建成功：用户名admin，密码123456")

# ====================== 程序入口 ======================
if __name__ == '__main__':
    # 初始化数据（创建数据表和默认用户）
    init_data()
    
    # 启动服务（0.0.0.0允许局域网/外网访问）
    app.run(
        host='0.0.0.0',  # 允许所有IP访问
        port=5000,       # 端口号
        debug=False      # 生产环境请关闭debug！
    )