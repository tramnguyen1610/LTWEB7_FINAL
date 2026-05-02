from django.shortcuts import render, redirect
from django.contrib import messages
from django.db.models import Sum, Q
from django.utils import timezone
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
import datetime
from .models import RewardPenalty
from apps.employees.models import Employee


def reward_penalty_form(request):
    """Xử lý hiển thị và lưu form thiết lập Thưởng/Phạt"""
    if request.method == "POST":
        # Lấy dữ liệu từ thuộc tính 'name' của các thẻ HTML
        employee_id = request.POST.get('employee')
        rp_type = request.POST.get('type')
        date_applied = request.POST.get('date_applied')
        reason = request.POST.get('reason')
        amount = request.POST.get('amount')

        try:
            # Truy vấn đối tượng nhân viên từ ID
            employee = Employee.objects.get(pk=employee_id)

            # Lưu vào database thông qua Model
            RewardPenalty.objects.create(
                employee=employee,
                type=rp_type,
                amount=amount,
                reason=reason,
                date_applied=date_applied
            )

            # Thông báo thành công và chuyển hướng
            messages.success(request, "Lưu thiết lập thưởng/phạt thành công!")
            return redirect('reward_list')

        except Exception as e:
            messages.error(request, f"Lỗi khi lưu: {str(e)}")
    employees = Employee.objects.filter(user__is_active=True).order_by('full_name')

    context = {
        'employees': employees,
        'today': timezone.now().date(),
    }
    return render(request, 'reward_penalty/form.html', context)


def reward_penalty_list(request):
    """Xử lý danh sách, tìm kiếm, lọc và thống kê Thưởng/Phạt"""

    # 1. Lấy dữ liệu lọc từ thanh Filter
    search_name = request.GET.get('q', '')
    filter_type = request.GET.get('type', '')
    filter_month = request.GET.get('month', '')

    # 2. Truy vấn gốc (Queryset) - Giữ nguyên lịch sử của cả người cũ để theo dõi sổ sách
    history_list = RewardPenalty.objects.all().order_by('-date_applied', '-rp_id')

    # 3. Thực hiện lọc dữ liệu linh hoạt
    if search_name:
        q = search_name.strip()
        q_clean = q.upper().replace('NV', '').lstrip('0')

        history_list = history_list.filter(
            Q(employee__full_name__icontains=q) |  # tìm theo tên
            Q(employee__employee_id__icontains=q_clean)  # tìm theo mã
        )
    if filter_type:
        history_list = history_list.filter(type=filter_type)

    if filter_month:
        try:
            year, month = filter_month.split('-')
            history_list = history_list.filter(date_applied__year=year, date_applied__month=month)
        except ValueError:
            pass

    # 4. Phân trang (Pagination) - Mỗi trang hiện 10 dòng
    paginator = Paginator(history_list, 10)
    page_number = request.GET.get('page')
    history = paginator.get_page(page_number)

    # 5. Tính toán thống kê
    total_employees = Employee.objects.filter(user__is_active=True).count()
    now = timezone.now()

    reward_data = RewardPenalty.objects.filter(
        type='reward',
        date_applied__month=now.month,
        date_applied__year=now.year
    ).aggregate(Sum('amount'))
    total_reward = reward_data['amount__sum'] or 0

    penalty_data = RewardPenalty.objects.filter(
        type='penalty',
        date_applied__month=now.month,
        date_applied__year=now.year
    ).aggregate(Sum('amount'))
    total_penalty = penalty_data['amount__sum'] or 0

    context = {
        'history': history,
        'total_employees': total_employees,
        'total_reward': total_reward,
        'total_penalty': total_penalty,
    }
    return render(request, 'reward_penalty/list.html', context)


@login_required
def my_reward_penalty_view(request):
    """View hiển thị lịch sử thưởng/phạt cho nhân viên đăng nhập"""
    # Tránh admin truy cập nhầm
    if request.user.is_staff:
        return redirect('dashboard_manager')

    employee = getattr(request.user, 'employee', None)

    # Lấy tháng từ form, mặc định là tháng hiện tại
    month_str = request.GET.get('month', datetime.date.today().strftime('%Y-%m'))
    try:
        year, month = month_str.split('-')
    except ValueError:
        month_str = datetime.date.today().strftime('%Y-%m')
        year, month = month_str.split('-')

    records = []
    total_reward = 0
    total_penalty = 0

    if employee:
        # Lấy lịch sử trong tháng, xếp mới nhất lên đầu
        records = RewardPenalty.objects.filter(
            employee=employee,
            date_applied__year=year,
            date_applied__month=month
        ).order_by('-date_applied', '-rp_id')

        # Tính tổng thưởng/phạt
        reward_agg = records.filter(type='reward').aggregate(Sum('amount'))
        penalty_agg = records.filter(type='penalty').aggregate(Sum('amount'))

        total_reward = reward_agg['amount__sum'] or 0
        total_penalty = penalty_agg['amount__sum'] or 0

    def format_vnd(value):
        return "{:,.0f}".format(value or 0).replace(",", ".")

    context = {
        'employee': employee,
        'selected_month': month_str,
        'records': records,
        'total_reward': format_vnd(total_reward),
        'total_penalty': format_vnd(total_penalty),
    }

    return render(request, 'reward_penalty/xem_thuong_phat_nv.html', context)