// helper functions to dynamically update page without refreshing 

// constructs the html for a new row for a new exec member then adds it to the existing exec list
function addExecMember() {
    const row = document.createElement('div');
    row.className = 'exec-row';
    row.innerHTML = `
        <input type="text" name="exec_computing_id[]" placeholder="Computing ID">
        <input type="text" name="exec_role[]" placeholder="Role/Title">
        <label class="exec-perm-check">
            <input type="hidden" name="exec_can_edit[]" value="1">
            <input type="checkbox" checked onchange="this.previousElementSibling.value = this.checked ? '1' : '0'">
            <span>Can Edit</span>
        </label>
        <button type="button" class="btn-remove" onclick="removeExecMember(this)">Remove</button>
    `;
    document.getElementById('exec-list').appendChild(row);
}

// when some remove button is pressed, that button and the parent element (the whole row) is removed and not included in form
function removeExecMember(btn) {
    btn.parentElement.remove();
}
