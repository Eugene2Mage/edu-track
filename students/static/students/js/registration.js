document.addEventListener('DOMContentLoaded', function () {
    const addButton = document.getElementById('add-guardian');
    const template = document.getElementById('guardian-form-template');
    const formList = document.getElementById('guardian-form-list');
    const totalForms = document.getElementById('id_guardians-TOTAL_FORMS');
    const maxForms = document.getElementById('id_guardians-MAX_NUM_FORMS');
    if (!addButton || !template || !formList || !totalForms) return;

    addButton.addEventListener('click', function () {
        const index = Number(totalForms.value);
        const maximum = maxForms ? Number(maxForms.value) : Number.MAX_SAFE_INTEGER;
        if (index >= maximum) return;

        const wrapper = document.createElement('div');
        wrapper.innerHTML = template.innerHTML.replace(/__prefix__/g, String(index));
        formList.appendChild(wrapper.firstElementChild);
        totalForms.value = String(index + 1);
    });
});
