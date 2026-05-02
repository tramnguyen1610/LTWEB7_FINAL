from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.utils.timezone import now
from django.utils import timezone
from apps.employees.models import Employee
from apps.reward_penalty.models import RewardPenalty
from apps.attendance.models import Attendance
from apps.schedule.models import ScheduleRegistration
import datetime

from apps.employees.models import Employee
from apps.salary.models import SalaryLevel
from apps.salary.models import Payroll
from apps.reward_penalty.models import RewardPenalty
from apps.employees.models import Employee
from apps.schedule.models import ScheduleRegistration
# 1. HÀM ĐĂNG NHẬP

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard_manager' if request.user.is_staff else 'dashboard_employee')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('dashboard_manager' if user.is_staff else 'dashboard_employee')

        return render(request, 'auth/auth.html', {'error': 'Sai tài khoản hoặc mật khẩu!'})
    return render(request, 'auth/auth.html')

##nhân viên
@login_required
def dashboard_employee(request):
    if request.user.is_staff:
        return redirect('dashboard_manager')

    try:
        employee = request.user.employee
        display_name = employee.full_name
    except:
        employee = None
        display_name = request.user.username

    now = timezone.now()

    context = {
        'employee': employee,
        'display_name': display_name,
        'current_time': now, # Thêm dòng này
    }
    return render(request, 'dashboard/dashboard_employees.html', context)
def format_vnd(value):
    """Hàm định dạng số thành chuỗi tiền tệ VNĐ: 1.000.000"""
    return "{:,.0f}".format(value or 0).replace(",", ".")

##quản lý


from auditlog.models import LogEntry # Nhớ thêm dòng import này ở đầu file views.py

@login_required
def dashboard_manager(request):
    total_emp = Employee.objects.count()
    reward_data = RewardPenalty.objects.filter(type='reward').aggregate(total=Sum('amount'))
    penalty_data = RewardPenalty.objects.filter(type='penalty').aggregate(total=Sum('amount'))

    total_reward = reward_data['total'] or 0
    total_penalty = penalty_data['total'] or 0

    recent_activities = []

    # 1. Lấy logs từ thư viện auditlog (Tự động lấy hoạt động của TẤT CẢ mọi người)
    # Lấy 10 cái mới nhất, dùng select_related để truy vấn nhanh hơn
    recent_logs = LogEntry.objects.select_related('actor', 'content_type') \
        .exclude(content_type__model='payroll') \
        .all().order_by('-timestamp')[:4]

    # 2. Tính toán các con số thống kê cho các ô phía trên (image_c11efd.png)
    total_emp = Employee.objects.count()

    # Tính tổng thưởng
    reward_data = RewardPenalty.objects.filter(type='reward').aggregate(total=Sum('amount'))
    total_reward = reward_data['total'] or 0

    # Tính tổng phạt
    penalty_data = RewardPenalty.objects.filter(type='penalty').aggregate(total=Sum('amount'))
    total_penalty = penalty_data['total'] or 0
    # 2. Bản đồ để dịch tên Model sang Tiếng Việt và Icon tương ứng[cite: 2]
    model_info = {
        'employee': {'label': 'NHÂN VIÊN', 'icon': 'badge'},
        'attendance': {'label': 'CHẤM CÔNG', 'icon': 'how_to_reg'},
        'salarylevel': {'label': 'THIẾT LẬP MỨC LƯƠNG', 'icon': 'settings_suggest'},
        'rewardpenalty': {'label': 'THƯỞNG/PHẠT', 'icon': 'military_tech'},
        'scheduleregistration': {'label': 'ĐĂNG KÝ LỊCH', 'icon': 'event_note'},
        'schedule': {'label': 'LỊCH LÀM', 'icon': 'calendar_month'},
    }

    recent_activities = []
    for log in recent_logs:
        # Lấy tên model viết thường (ví dụ: 'employee')[cite: 2]
        m_name = log.content_type.model
        info = model_info.get(m_name, {'label': m_name.upper(), 'icon': 'history'})

        # Xác định chữ hiển thị cho hành động (0: Thêm, 1: Sửa, 2: Xóa)[cite: 2]
        if log.action == 0:
            action_text = "vừa thêm mới"
        elif log.action == 1:
            action_text = "vừa cập nhật thông tin"
        else:
            action_text = "vừa xóa dữ liệu"

        recent_activities.append({
            # Lấy tên người thực hiện thực tế từ log[cite: 2]
            'user': log.actor.get_full_name().upper() or log.actor.username.upper() if log.actor else "HỆ THỐNG",
            'action': f"{action_text} {info['label'].lower()}",
            'icon': info['icon'],
            'type_label': info['label'],
            'type_tag': m_name, # Sẽ khớp với CSS .tag-employee, .tag-payroll... Hải đã viết[cite: 1]
            'created_at': log.timestamp # Dùng cho filter |timesince ngoài HTML[cite: 2]
        })

    return render(request, 'dashboard/dashboard_manager.html', {
        'recent_activities': recent_activities, # Trả về danh sách đã được sắp xếp theo thời gian thực[cite: 2]
        'total_employees': Employee.objects.count(),
        'total_reward': total_reward,  # Thêm dòng này để truyền tổng thưởng
        'total_penalty': total_penalty,  # Thêm dòng này để truyền tổng phạt
    })
# HÀM ĐĂNG XUẤT
@login_required
def logout_view(request):
    logout(request)
    return redirect('login')