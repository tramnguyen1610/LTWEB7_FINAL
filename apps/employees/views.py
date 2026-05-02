from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q
from django.http import JsonResponse
from .models import Employee, Position
from django.contrib.auth.models import User


@login_required
@staff_member_required
def employee_list(request):
    """Danh sách nhân viên có tìm kiếm và lọc."""
    search_keyword = request.GET.get('search', '').strip()
    position_id = request.GET.get('position', '')
    status_filter = request.GET.get('status', '')
    gender_filter = request.GET.get('gender', '')

    employees = Employee.objects.select_related('position', 'user').all()

    if search_keyword:
        employees = employees.filter(
            Q(full_name__icontains=search_keyword) |
            Q(employee_id__icontains=search_keyword) |
            Q(phone_number__icontains=search_keyword) |
            Q(citizen_id__icontains=search_keyword) |
            Q(user__username__icontains=search_keyword)
        )

    if position_id:
        employees = employees.filter(position_id=position_id)
    if status_filter:
        employees = employees.filter(status=status_filter)
    if gender_filter:
        employees = employees.filter(gender=gender_filter)


    positions = Position.objects.all()
    employees_list = Employee.objects.all().order_by('employee_id')
    paginator = Paginator(employees, 10)
    page = request.GET.get('page', 1)

    try:
        employees_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        employees_page = paginator.page(1)

    context = {
        'employees': employees_page,
        'search_keyword': search_keyword,
        'selected_position': position_id,
        'selected_status': status_filter,
        'selected_gender': gender_filter,
        'positions': positions,
        'total_results': employees.count(),
    }
    return render(request, 'employees/list.html', context)


@login_required
@staff_member_required
def employee_add(request):
    positions = Position.objects.all()
    if request.method == 'POST':
        try:
            username = request.POST.get('username')
            # Kiểm tra trùng username
            if User.objects.filter(username=username).exists():
                messages.error(request, f'Tên đăng nhập "{username}" đã tồn tại!')
                return render(request, 'employees/add.html', {'positions': positions})

            # 1. Tạo User hệ thống
            user = User.objects.create_user(
                username=username,
                email=request.POST.get('email'),
                password=request.POST.get('password')
            )
            user.is_active = True  # Mặc định tài khoản Active
            user.save()

            # 2. Tạo Employee dựa trên model của bạn
            employee = Employee(
                user=user,
                full_name=request.POST.get('full_name'),
                avatar=request.FILES.get('avatar'),
                date_of_birth=request.POST.get('date_of_birth') or None,
                gender=request.POST.get('gender'),
                phone_number=request.POST.get('phone_number'),
                hire_date=request.POST.get('hire_date') or None,
                bank_name=request.POST.get('bank_name', ''),
                bank_account=request.POST.get('bank_account', ''),
                citizen_id=request.POST.get('citizen_id'),
                position_id=request.POST.get('position'),
                status='probation',
                is_active_employee=True  # Mặc định Đang làm việc
            )
            employee.save()

            messages.success(request, f'Thêm nhân viên {employee.full_name} thành công!')
            return redirect('employees:employee_list')

        except Exception as e:
            messages.error(request, f'Lỗi hệ thống: {str(e)}')

    return render(request, 'employees/add.html', {'positions': positions})
@login_required
@staff_member_required
def employee_edit(request, employee_id):
    """Chỉnh sửa thông tin nhân viên"""
    employee = get_object_or_404(Employee, employee_id=employee_id)
    positions = Position.objects.all()

    if request.method == 'POST':
        try:
            user = employee.user
            # Chỉ cập nhật is_active nếu chọn Nghỉ làm
            is_active = request.POST.get('is_active_employee') == 'True'
            user.is_active = is_active  # Vô hiệu hóa truy cập hệ thống

            if request.POST.get('email'):
                user.email = request.POST.get('email')

            new_password = request.POST.get('password')
            if new_password and len(new_password) >= 6:
                user.set_password(new_password)
            user.save()

            if request.FILES.get('avatar'):
                employee.avatar = request.FILES.get('avatar')

            employee.phone_number = request.POST.get('phone_number', employee.phone_number)
            employee.bank_name = request.POST.get('bank_name', employee.bank_name)
            employee.bank_account = request.POST.get('bank_account', employee.bank_account)
            employee.citizen_id = request.POST.get('citizen_id', employee.citizen_id)
            employee.position_id = request.POST.get('position')
            employee.status = request.POST.get('status')
            employee.gender = request.POST.get('gender', employee.gender)

            dob = request.POST.get('date_of_birth')
            if dob: employee.date_of_birth = dob

            employee.save()
            messages.success(request, f'Cập nhật thành công nhân viên {employee.full_name}!')
            return redirect('employees:employee_list')
        except Exception as e:
            messages.error(request, f'Lỗi khi lưu: {str(e)}')

    return render(request, 'employees/edit.html', {'employee': employee, 'positions': positions})


@login_required
@staff_member_required
def employee_detail(request, employee_id):
    """Xem chi tiết nhân viên"""
    employee = get_object_or_404(Employee, employee_id=employee_id)
    context = {
        'employee': employee,
        'work_days': 0,
        'work_hours': 0,
        'reward_penalty': '0 VNĐ',
    }
    return render(request, 'employees/detail.html', context)


@login_required
@staff_member_required
def employee_search_ajax(request):
    """API tìm kiếm nhân viên realtime"""
    keyword = request.GET.get('q', '').strip()
    if keyword:
        employees = Employee.objects.select_related('position').filter(
            Q(full_name__icontains=keyword) |
            Q(employee_id__icontains=keyword) |
            Q(phone_number__icontains=keyword)
        )[:10]
    else:
        employees = Employee.objects.select_related('position').all()[:10]

    data = []
    for emp in employees:
        data.append({
            'id': f'NV{emp.employee_id:03d}',
            'full_name': emp.full_name,
            'phone_number': emp.phone_number,
            'position': emp.position.position_name,
            'status': emp.status,
            'status_text': 'Chính thức' if emp.status == 'official' else 'Thử việc',
            'url': f'/employees/detail/{emp.employee_id}/'
        })
    return JsonResponse({'success': True, 'data': data, 'total': len(data)})


@login_required
def my_profile_view(request):
    """Trang hồ sơ cá nhân của nhân viên đang đăng nhập"""
    employee = Employee.objects.select_related('position', 'user').filter(user=request.user).first()
    return render(request, 'employees/ho_so_nv.html', {'employee': employee})