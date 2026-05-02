import pandas as pd
import json
from datetime import datetime, timedelta
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from apps.attendance.models import Attendance, Shift, ShiftInstance
from apps.employees.models import Employee



# 1. HÀM DÙNG CHUNG
def get_dynamic_attendance_data():
    attendances = Attendance.objects.select_related('employee').all().order_by('-attendance_date')
    data = []
    days_vn = {0: 'T2', 1: 'T3', 2: 'T4', 3: 'T5', 4: 'T6', 5: 'T7', 6: 'CN'}
    for att in attendances:
        in_time = att.check_in_time.strftime('%H:%M') if att.check_in_time else '--:--'
        out_time = att.check_out_time.strftime('%H:%M') if att.check_out_time else '--:--'
        hours = round(att.work_hours, 2) if att.work_hours else 0
        data.append({
            'db_id': att.attendance_id,
            'id': f"NV{att.employee.employee_id:03d}",
            'name': att.employee.full_name,
            'day': days_vn[att.attendance_date.weekday()],
            'date': att.attendance_date.strftime('%d/%m/%Y'),
            'in': in_time,
            'out': out_time,
            'hours': f"{hours} giờ",
            'status': att.status
        })
    return json.dumps(data)

def cham_cong_dashboard(request):
    # Trỏ thẳng về xử lý chấm công vì cậu không xài cham_cong.html nữa
    return redirect('attendance:xu_ly_cham_cong')


@login_required
def xu_ly_cham_cong(request):
    today = datetime.now()
    first_day = today.replace(day=1)
    last_day = (first_day + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    context = {
        'default_from_date': first_day.strftime('%Y-%m-%d'),
        'default_to_date': last_day.strftime('%Y-%m-%d'),
        'current_month': today.strftime("%m/%Y"),
    }
    return render(request, 'attendance/xu_ly_cham_cong.html', context)


def chinh_sua_cham_cong(request):
    return render(request, 'attendance/chinh_sua_cham_cong.html', {'attendance_json': get_dynamic_attendance_data()})


def xem_cham_cong(request):
    return render(request, 'attendance/xem_cham_cong.html', {'attendance_json': get_dynamic_attendance_data()})

# 3. CÁC API XỬ LÝ (Upload file, Lưu, Chỉnh sửa)
@csrf_protect
@require_http_methods(["POST"])
def attendance_check(request):
    """API: Kiểm tra và bóc tách dữ liệu từ file Excel/CSV"""
    try:
        tu_ngay_str = request.POST.get('date_from')
        file_upload = request.FILES.get('attendance_file')

        if not file_upload:
            return JsonResponse({'success': False, 'error': 'Vui lòng chọn file chấm công'}, status=400)

        # Xác định tháng/năm từ input
        try:
            thang_nam = datetime.strptime(tu_ngay_str, "%Y-%m-%d").strftime("%m/%Y") if tu_ngay_str else datetime.now().strftime("%m/%Y")
        except:
            thang_nam = datetime.now().strftime("%m/%Y")

        # Đọc file Excel/CSV
        try:
            if file_upload.name.endswith('.csv'):
                df = pd.read_csv(file_upload, encoding='utf-8')
            else:
                df = pd.read_excel(file_upload)
        except Exception as e:
            return JsonResponse({'success': False, 'error': f'Lỗi đọc file: {str(e)}'}, status=400)

        emp_dict = {}

        for index, row in df.iterrows():
            try:
                ma_nv = str(row.iloc[0]).strip()
                ten_nv = str(row.iloc[1]).strip()

                if pd.isna(ma_nv) or ma_nv == 'nan' or 'Mã' in ma_nv or not ma_nv:
                    continue

                ma_nv = ma_nv.zfill(5)

                if ma_nv not in emp_dict:
                    emp_dict[ma_nv] = {
                        "ma": ma_nv,
                        "ten": ten_nv,
                        "gio": 0.0,
                        "days": []
                    }
                for day_idx in range(4, len(row)):
                    day = day_idx - 3
                    cell_data = str(row.iloc[day_idx]).strip()

                    if pd.isna(cell_data) or cell_data == 'nan' or cell_data == 'OFF' or cell_data == '':
                        continue

                    try:
                        if '-' in cell_data:
                            gio_vao, gio_ra = cell_data.split('-')
                            t_in = datetime.strptime(gio_vao.strip(), "%H:%M")
                            t_out = datetime.strptime(gio_ra.strip(), "%H:%M")

                            if t_out < t_in:
                                t_out = t_out.replace(day=t_out.day + 1)

                            hours = (t_out - t_in).total_seconds() / 3600.0
                            emp_dict[ma_nv]["gio"] += hours

                            emp_dict[ma_nv]["days"].append({
                                "day": day,
                                "date": f"{day:02d}/{thang_nam}",
                                "in": gio_vao.strip(),
                                "out": gio_ra.strip(),
                                "hours": round(hours, 2)
                            })
                    except ValueError:
                        continue
            except Exception as e:
                continue

        employees_data = list(emp_dict.values())
        for emp in employees_data:
            emp["gio"] = round(emp["gio"], 2)

        total = len(employees_data)
        with_hours = len([e for e in employees_data if e["gio"] > 0])
        zero_hours = total - with_hours

        return JsonResponse({
            'success': True,
            'employees': employees_data,
            'month': thang_nam,
            'total': total,
            'with_hours': with_hours,
            'zero_hours': zero_hours,
            'message': f'Đọc thành công {total} nhân viên'
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Lỗi server: {str(e)}'}, status=500)


@csrf_protect
@require_http_methods(["POST"])
def attendance_confirm(request):
    """API: Lưu dữ liệu vào DB sau khi duyệt"""
    try:
        data = json.loads(request.body)
        employees_data = data.get('employees', [])

        default_shift, _ = Shift.objects.get_or_create(
            shift_name="Ca làm việc (từ Excel)",
            defaults={'start_time': '07:30', 'end_time': '22:30'}
        )

        records_saved = 0

        for emp_data in employees_data:
            try:
                ma_nv = int(emp_data.get('ma', 0))
                employee = Employee.objects.get(employee_id=ma_nv)
            except (ValueError, Employee.DoesNotExist):
                continue


            for day_data in emp_data.get('days', []):
                try:
                    # Bóc tách ngày và giờ
                    att_date = datetime.strptime(day_data['date'], "%d/%m/%Y").date()
                    check_in = datetime.strptime(day_data['in'], "%H:%M").time()
                    check_out = datetime.strptime(day_data['out'], "%H:%M").time()
                    hours = float(day_data['hours'])
                except Exception:
                    continue

                shift_instance, _ = ShiftInstance.objects.get_or_create(
                    shift=default_shift,
                    work_date=att_date
                )

                Attendance.objects.update_or_create(
                    employee=employee,
                    attendance_date=att_date,
                    defaults={
                        'shift_instance': shift_instance,
                        'check_in_time': check_in,
                        'check_out_time': check_out,
                        'work_hours': hours,
                        'status': 'Present'
                    }
                )
                records_saved += 1

        return JsonResponse({'success': True, 'message': f'Đã chốt và lưu thành công {records_saved} ngày công!'})

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@csrf_protect
@require_http_methods(["POST"])
def update_attendance_api(request, db_id):
    """API: Chỉnh sửa giờ từ Popup"""
    try:
        data = json.loads(request.body)
        attendance = Attendance.objects.get(attendance_id=db_id)
        if 'check_in' in data and data['check_in']:
            attendance.check_in_time = datetime.strptime(data['check_in'], "%H:%M").time()
        if 'check_out' in data and data['check_out']:
            attendance.check_out_time = datetime.strptime(data['check_out'], "%H:%M").time()

        if attendance.check_in_time and attendance.check_out_time:
            t_in = datetime.combine(attendance.attendance_date, attendance.check_in_time)
            t_out = datetime.combine(attendance.attendance_date, attendance.check_out_time)
            if t_out < t_in: t_out += timedelta(days=1)
            attendance.work_hours = (t_out - t_in).total_seconds() / 3600.0

        attendance.save()
        return JsonResponse({'success': True, 'message': 'Cập nhật thành công'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def my_attendance_view(request):
    """Trang xem lịch sử chấm công cá nhân của nhân viên"""

    if request.user.is_staff:
        return redirect('attendance:cham_cong')

    employee = getattr(request.user, 'employee', None)
    month_str = request.GET.get('month')
    if not month_str:
        month_str = timezone.now().strftime('%Y-%m')

    try:
        year, month = month_str.split('-')
    except ValueError:
        year, month = timezone.now().year, timezone.now().month

    records = []
    stats = {
        'total_days': 0,
        'total_hours': 0.0,
        'late_days': 0,
        'missing_days': 0
    }

    if employee:
        attendances = Attendance.objects.filter(
            employee=employee,
            attendance_date__year=year,
            attendance_date__month=month
        ).select_related('shift_instance__shift').order_by('-attendance_date')

        stats['total_days'] = attendances.count()

        for att in attendances:
            if att.work_hours:
                stats['total_hours'] += float(att.work_hours)

            if att.late_hours and att.late_hours > 0:
                stats['late_days'] += 1

            if not att.check_in_time or not att.check_out_time:
                stats['missing_days'] += 1

            try:
                shift_name = att.shift_instance.shift.shift_name
            except AttributeError:
                shift_name = "Ca làm việc"

            records.append({
                'shift_name': shift_name,
                'date': att.attendance_date,
                'in_time': att.check_in_time,
                'out_time': att.check_out_time,
                'late_minutes': int(att.late_hours * 60) if att.late_hours else 0,
            })

        stats['total_hours'] = round(stats['total_hours'], 1)

    context = {
        'employee': employee,
        'selected_month': month_str,
        'records': records,
        'stats': stats,
    }

    return render(request, 'attendance/xem_cham_cong_nv.html', context)