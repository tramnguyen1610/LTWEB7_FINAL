from django.urls import path
from . import views  # Import views cùng thư mục
app_name = 'reward_penalty'
urlpatterns = [
    path('thiet-lap/', views.reward_penalty_form, name='reward_create'),
    path('xem-thong-tin/', views.reward_penalty_list, name='reward_list'),

path('thuong-phat-cua-toi/', views.my_reward_penalty_view, name='xem_thuong_phat_nv'),
]