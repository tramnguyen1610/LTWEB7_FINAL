import datetime
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.db.models import Sum
from django.contrib.auth.decorators import login_required

# --- IMPORT MODELS TỪ CÁC APPS ---
from .models import Payroll, SalaryLevel
from apps.employees.models import Employee
from apps.attendance.models import Attendance
from apps.reward_penalty.models import RewardPenalty
from .logic import calculate_payroll_data

# --- QUẢN LÝ LƯƠNG (DÀNH CHO QUẢN LÝ) ---

def xem_thong_tin_luong(request):
    """View hiển thị danh sách lương ra màn hình"""
    payrolls = Payroll.objects.select_related('employee').all().order_by('-payroll_period')
    context = {'payrolls': payrolls}
    return render(request, 'salary/xem_thong_tin_luong.html', context)

def thiet_lap_muc_luong(request):
    """View hiển thị danh sách các mức lương theo vị trí"""
    salary_levels = SalaryLevel.objects.select_related('position').all().order_by('position__position_name')
    return render(request, 'salary/thiet_lap_muc_luong.html', {'salary_levels': salary_levels})


def cap_nhat_muc_luong(request):
    """Hàm xử lý cập nhật lương từ Popup"""
    if request.method == 'POST':
        level_id = request.POST.get('level_id')
        new_salary_raw = request.POST.get('new_salary')  # Lấy dữ liệu dạng chuỗi (ví dụ: "20000")

        if level_id and new_salary_raw:
            sl = get_object_or_404(SalaryLevel, pk=level_id)

            try:
                # QUAN TRỌNG: Ép kiểu dữ liệu từ chuỗi sang số (float hoặc Decimal)
                # Điều này giúp hàm __str__ trong models.py chạy được định dạng :.,0f
                sl.base_salary = float(new_salary_raw)
                sl.save()
            except ValueError:
                # Nếu người dùng nhập không phải là số thì bỏ qua không lưu
                pass

    return redirect('salary:thiet_lap_muc_luong')
def tinh_luong(request):
    """Hiển thị giao diện trang tính lương"""
    return render(request, 'salary/tinh_luong.html')

def api_preview_tinh_luong(request):
    """API trả về dữ liệu xem trước: Tổng NV, Tổng giờ, Dự kiến tiền (Trừ Quản lý)"""
    period = request.GET.get('period')  # Định dạng 'MM-YYYY'
    if not period:
        return JsonResponse({'error': 'Thiếu kỳ lương'}, status=400)

    try:
        month, year = map(int, period.split('-'))
        employees = Employee.objects.filter(
            attendance__attendance_date__month=month,
            attendance__attendance_date__year=year
        ).exclude(position__position_name__icontains="Quản lý").distinct()

        total_employees = employees.count()
        total_hours = Attendance.objects.filter(
            attendance_date__month=month,
            attendance_date__year=year
        ).exclude(employee__position__position_name__icontains="Quản lý").aggregate(
            Sum('work_hours'))['work_hours__sum'] or 0

        total_estimated = 0
        for emp in employees:
            data = calculate_payroll_data(emp, period)
            total_estimated += data['total_salary']

        return JsonResponse({
            'total_employees': total_employees,
            'total_hours': round(float(total_hours), 1),
            'total_estimated': float(total_estimated),
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def api_thuc_hien_tinh_luong(request):
    """Lưu bảng lương vào Database khi nhấn nút Bắt đầu tính"""
    if request.method == 'POST':
        period = request.POST.get('period')
        if not period:
            return JsonResponse({'status': 'error', 'message': 'Thiếu kỳ lương'}, status=400)

        month, year = map(int, period.split('-'))
        employees = Employee.objects.filter(
            attendance__attendance_date__month=month,
            attendance__attendance_date__year=year
        ).exclude(position__position_name__icontains="Quản lý").distinct()

        count = 0
        for emp in employees:
            Payroll.objects.filter(employee=emp, payroll_period=period).delete()
            Payroll.objects.create(employee=emp, payroll_period=period)
            count += 1

        return JsonResponse({
            'status': 'success',
            'message': f'Đã tính và lưu bảng lương thành công cho {count} nhân viên.'
        })
    return JsonResponse({'status': 'error', 'message': 'Yêu cầu không hợp lệ'}, status=400)

def ket_qua_tinh_luong(request):
    period = request.GET.get('period')
    if not period:
        return redirect('salary:tinh_luong')
    try:
        month, year = map(int, period.split('-'))
    except:
        return redirect('salary:tinh_luong')

    employees = Employee.objects.filter(
        attendance__attendance_date__month=month,
        attendance__attendance_date__year=year
    ).exclude(position__position_name__icontains="Quản lý").distinct()

    data = []
    total_salary_sum = 0
    for emp in employees:
        total_hours = Attendance.objects.filter(
            employee=emp,
            attendance_date__month=month,
            attendance_date__year=year
        ).aggregate(Sum('work_hours'))['work_hours__sum'] or 0

        salary_lv = emp.salary_level
        if salary_lv:
            if salary_lv.pay_type == 'MONTHLY':
                base_salary = salary_lv.base_salary
                total_salary = base_salary
                hourly_rate_display = f"{base_salary:,.0f}đ/tháng"
            else:
                hourly_rate = salary_lv.base_salary
                total_salary = hourly_rate * Decimal(str(total_hours))
                hourly_rate_display = f"{hourly_rate:,.0f}đ/giờ"
        else:
            total_salary = 0
            hourly_rate_display = "Chưa có mức lương"

        total_salary_sum += total_salary

        data.append({
            'employee_id': emp.employee_id,
            'full_name': emp.full_name,
            'position_name': emp.position.position_name,
            'hourly_rate_display': hourly_rate_display,
            'work_hours': total_hours,
            'total_salary': total_salary,
        })
    data = sorted(data, key=lambda x: x['employee_id'])

    context = {
        'period': period,
        'data': data,
        'total_sum': total_salary_sum,
    }
    return render(request, 'salary/ket_qua_tinh_luong.html', context)

def api_luu_bang_luong(request):
    if request.method == 'POST':
        period = request.POST.get('period')
        if not period:
            return JsonResponse({'status': 'error', 'message': 'Thiếu kỳ lương'}, status=400)
        try:
            month, year = map(int, period.split('-'))
        except:
            return JsonResponse({'status': 'error', 'message': 'Kỳ lương không hợp lệ'}, status=400)

        employees = Employee.objects.filter(
            attendance__attendance_date__month=month,
            attendance__attendance_date__year=year
        ).exclude(position__position_name__icontains="Quản lý").distinct()

        count = 0
        for emp in employees:
            total_bonus = RewardPenalty.objects.filter(
                employee=emp, type='reward', date_applied__month=month, date_applied__year=year
            ).aggregate(Sum('amount'))['amount__sum'] or 0

            total_penalty = RewardPenalty.objects.filter(
                employee=emp, type='penalty', date_applied__month=month, date_applied__year=year
            ).aggregate(Sum('amount'))['amount__sum'] or 0

            Payroll.objects.filter(employee=emp, payroll_period=period).delete()
            Payroll.objects.create(
                employee=emp,
                payroll_period=period,
                total_bonus=total_bonus,
                total_penalty=total_penalty
            )
            count += 1

        return JsonResponse({'status': 'success', 'message': f'Đã lưu bảng lương cho {count} nhân viên.'})

    return JsonResponse({'status': 'error', 'message': 'Yêu cầu không hợp lệ'}, status=400)

def api_danh_sach_luong(request):
    period = request.GET.get('period')
    if not period:
        return JsonResponse({'data': []})

    try:
        month, year = map(int, period.split('-'))
        payrolls = Payroll.objects.filter(
            payroll_period=period
        ).select_related('employee', 'employee__position', 'employee__salary_level')

        data = []
        for p in payrolls:
            emp = p.employee
            hours = Attendance.objects.filter(
                employee=emp, attendance_date__month=month, attendance_date__year=year
            ).aggregate(Sum('work_hours'))['work_hours__sum'] or 0

            rate = emp.salary_level.base_salary if emp.salary_level else 0
            level_name = emp.salary_level.level_name if emp.salary_level else "Chưa thiết lập"

            base_salary = float(rate) * float(hours)
            bonus = float(p.total_bonus)
            penalty = float(p.total_penalty)
            total_salary = base_salary + bonus - penalty

            data.append({
                'id': f"NV{emp.employee_id:03d}",
                'name': emp.full_name,
                'role': emp.position.position_name,
                'level_name': level_name,
                'rate': float(rate),
                'hours': float(hours),
                'base_salary': base_salary,
                'bonus': bonus,
                'penalty': penalty,
                'total_salary': total_salary,
                'avatar': f'https://ui-avatars.com/api/?name={emp.full_name}&background=8B1A2B&color=fff'
            })

        data = sorted(data, key=lambda x: x['id'])
        return JsonResponse({'data': data})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

# --- XEM LƯƠNG NHÂN VIÊN ---

@login_required
def my_salary_view(request):
    if request.user.is_staff:
        return redirect('dashboard_manager')

    employee = getattr(request.user, 'employee', None)
    if not employee:
        return render(request, 'salary/xem_luong_nv.html', {'error': 'Không tìm thấy hồ sơ.'})

    selected_month = request.GET.get('month')
    if not selected_month:
        now = datetime.datetime.now()
        selected_month = f"{now.year}-{now.month:02d}"

    try:
        year, month = selected_month.split('-')
        period_for_db = f"{int(month):02d}-{year}"
    except:
        return redirect('salary:my_salary_view')

    payroll = Payroll.objects.filter(employee=employee, payroll_period=period_for_db).first()

    context = {
        'employee': employee,
        'selected_month': selected_month,
    }

    if payroll:
        # Tính toán số giờ làm việc tạm thời từ bảng Attendance
        work_hours_sum = Attendance.objects.filter(
            employee=employee,
            attendance_date__month=int(month),
            attendance_date__year=int(year)
        ).aggregate(Sum('work_hours'))['work_hours__sum'] or 0

        context.update({
            'total_hours': work_hours_sum, # Thay vì gọi payroll.total_work_hours bị lỗi
            'base_salary': payroll.total_salary,
            'total_bonus': payroll.total_bonus,
            'total_penalty': payroll.total_penalty,
            'final_salary': payroll.net_salary,
        })

        if hasattr(employee, 'salary_level') and employee.salary_level:
            context['hourly_rate'] = employee.salary_level.base_salary
    else:
        context.update({
            'total_hours': 0,
            'base_salary': 0,
            'total_bonus': 0,
            'total_penalty': 0,
            'final_salary': 0,
            'hourly_rate': 0
        })

    return render(request, 'salary/xem_luong_nv.html', context)