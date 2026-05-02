//  CHỌN LOẠI THƯỞNG / PHẠT
function setType(btn) {
   document.querySelectorAll('.type-btn').forEach(b => b.classList.remove('active'));
   btn.classList.add('active');
   document.getElementById('reward_type').value = btn.getAttribute('data-value');
}

//CHỌN SỐ TIỀN NHANH

function setQuickAmount(element, value) {
   document.querySelectorAll('.q-btn').forEach(btn => btn.classList.remove('selected'));
   element.classList.add('selected');


   const amountInput = document.getElementById('amount_input');
   if (amountInput) amountInput.value = value;
}


// bỏ highlight nếu nhập tay
document.getElementById('amount_input')?.addEventListener('input', function () {
   document.querySelectorAll('.q-btn').forEach(btn => btn.classList.remove('selected'));
});


// GIỚI HẠN NGÀY TRONG THÁNG HIỆN TẠI

document.addEventListener("DOMContentLoaded", function () {


   const input = document.getElementById("date_applied");
   if (!input) return;


   const today = new Date();


   const firstDay = new Date(today.getFullYear(), today.getMonth(), 1);
   const lastDay = new Date(today.getFullYear(), today.getMonth() + 1, 0);

   const format = (d) => {
       const y = d.getFullYear();
       const m = String(d.getMonth() + 1).padStart(2, '0');
       const day = String(d.getDate()).padStart(2, '0');
       return `${y}-${m}-${day}`;
   };

   // set giới hạn
   input.min = format(firstDay);
   input.max = format(lastDay);


   // mặc định hôm nay
   input.value = format(today);


   // validate nếu user cố chọn sai
   input.addEventListener("change", function () {
       const selected = new Date(this.value);


       if (selected < firstDay || selected > lastDay) {
           alert("Chỉ được chọn ngày trong tháng hiện tại!");
           this.value = format(today);
       }
   });
});

