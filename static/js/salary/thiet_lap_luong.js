
function openModal(id, positionName, levelName, currentSalary, payTypeUnit) {
    document.getElementById('modal_level_id').value = id;

    document.getElementById('modal_level_desc').innerText = levelName;
    let cleanSalary = currentSalary.replace(/,/g, '').replace(/\./g, '');
    document.getElementById('modal_new_salary').value = cleanSalary;

    document.getElementById('modal_salary_label').innerText = "Mức lương mới (VND " + payTypeUnit + ")";

    document.getElementById('salaryModal').classList.add('show');
}
function closeModal() {

    document.getElementById('salaryModal').classList.remove('show');
}