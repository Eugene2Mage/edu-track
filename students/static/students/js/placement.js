document.addEventListener('DOMContentLoaded', function () {
    const dataElement = document.getElementById('placement-options');
    if (!dataElement) return;

    const schools = JSON.parse(dataElement.textContent);
    const schoolSelect = document.getElementById('id_school');
    const yearSelect = document.getElementById('id_academic_year');
    const gradeSelect = document.getElementById('id_grade');
    const streamSelect = document.getElementById('id_stream');
    if (!gradeSelect || !streamSelect) return;

    function replaceOptions(select, values, placeholder) {
        const selected = select.value;
        select.replaceChildren(new Option(placeholder, ''));
        values.forEach(function (item) {
            const option = new Option(item.label, item.id);
            if (item.grade_id !== undefined) option.dataset.grade = item.grade_id;
            select.add(option);
        });
        if (values.some(function (item) { return String(item.id) === selected; })) {
            select.value = selected;
        }
    }

    function currentSchool() {
        const selectedId = schoolSelect ? schoolSelect.value : (schools.length ? schools[0].id : null);
        return schools.find(function (item) {
            return String(item.id) === String(selectedId);
        });
    }

    function updateStreams() {
        const school = currentSchool();
        const streams = school
            ? school.streams.filter(function (item) {
                return String(item.grade_id) === String(gradeSelect.value);
            })
            : [];
        replaceOptions(streamSelect, streams, 'Select a stream');
    }

    function updateSchoolChoices() {
        const school = currentSchool();
        if (yearSelect) replaceOptions(yearSelect, school ? school.years : [], 'Select an academic year');
        replaceOptions(gradeSelect, school ? school.grades : [], 'Select a grade');
        updateStreams();
    }

    if (schoolSelect) schoolSelect.addEventListener('change', updateSchoolChoices);
    gradeSelect.addEventListener('change', updateStreams);

    const school = currentSchool();
    if (yearSelect && school) {
        replaceOptions(yearSelect, school.years, 'Select an academic year');
    }
    if (school) {
        replaceOptions(gradeSelect, school.grades, 'Select a grade');
        updateStreams();
    }
});
