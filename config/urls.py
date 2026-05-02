from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static
urlpatterns = [
    path('admin/', admin.site.urls),

    # TRANG CHỦ: Tự động dẫn về Dashboard của quản lý khi vừa mở web
    path('', lambda request: redirect('login'), name='home'),  # Chuyển gốc về login


    # ĐĂNG XUẤT: Trả về trang chủ/login sau khi logout
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),

    # KẾT NỐI APP NHÂN VIÊN
    path('employees/', include('apps.employees.urls')),
    path('luong/', include('apps.salary.urls', namespace='salary')),
    path('', include('apps.schedule.urls')),
    path('cham-cong/', include('apps.attendance.urls', namespace='attendance')),

    path('dashboard/', include('apps.accounts.urls')),
    path('thuong-phat/', include('apps.reward_penalty.urls', namespace='reward_penalty')),

    path('schedule/', include('apps.schedule.urls')),
    path('login/', auth_views.LoginView.as_view(template_name='auth/auth.html'), name='login'),
]+ static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)