async function portalRequest(path, options) {
    const response = await fetch("/api/" + path, options);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Request failed.");
    return data;
}

function profileDetails(record) {
    const list = document.createElement("dl");
    for (const [field, value] of Object.entries(record)) {
        const label = document.createElement("dt");
        label.textContent = field.replaceAll("_", " ");
        const detail = document.createElement("dd");
        detail.textContent = value ?? "—";
        list.append(label, detail);
    }
    list.className = "portal-details";
    return list;
}

async function loadOwnProfile() {
    const panel = document.getElementById("studentProfile");
    try {
        panel.replaceChildren(profileDetails(await portalRequest("student/profile")));
    } catch (error) {
        panel.textContent = error.message;
    }
}

document.addEventListener("click", async event => {
    const button = event.target.closest("[data-profile-id]");
    if (!button) return;
    const dialog = document.createElement("dialog");
    const close = document.createElement("button");
    close.textContent = "Close";
    close.className = "btn btn-outline";
    close.onclick = () => dialog.close();
    dialog.onclose = () => dialog.remove();
    dialog.append(close);
    document.body.append(dialog);
    dialog.showModal();
    try {
        const student = await portalRequest("faculty/students/" + button.dataset.profileId);
        dialog.prepend(profileDetails(student));
    } catch (error) {
        dialog.prepend(error.message);
    }
});

function initAssignmentCreation() {
    const form = document.getElementById("facultyAssignmentForm");
    const subject = form.elements.subject_id;
    const target = form.querySelector("#assignmentClass");
    const status = form.querySelector("[role=status]");
    const submit = form.querySelector("[type=submit]");
    subject.onchange = async () => {
        const id = subject.value;
        status.textContent = "";
        target.replaceChildren(new Option("Select class", ""));
        if (!id) return;
        try {
            const rows = await portalRequest("faculty/assignment-classes/" + id);
            if (subject.value !== id) return;
            for (const row of rows) {
                const label = [row.batch, "Year " + row.academic_year,
                    "Semester " + row.semester, "Section " + row.section].join(" · ");
                target.add(new Option(label, JSON.stringify(row)));
            }
            if (!rows.length) status.textContent = "No assigned classes for this subject.";
        } catch (error) {
            status.textContent = error.message;
        }
    };
    form.onsubmit = async event => {
        event.preventDefault();
        if (submit.disabled) return;
        submit.disabled = true;
        status.textContent = "Uploading...";
        try {
            const data = new FormData(form);
            for (const [key, value] of Object.entries(JSON.parse(target.value))) {
                data.set(key, value);
            }
            const result = await portalRequest("faculty/assignments", {method: "POST", body: data});
            if (!form.isConnected) return;
            const selected = JSON.parse(target.value);
            document.getElementById("filterSubject").value = data.get("subject_id");
            document.getElementById("filterYear").value = selected.academic_year;
            document.getElementById("filterSection").value = selected.section;
            form.reset();
            target.replaceChildren(new Option("Select a subject first", ""));
            status.textContent = result.message;
            await loadFacultyFilterAssignments();
            if (!form.isConnected) return;
            document.getElementById("filterAssignment").value = result.assignment_id;
            loadFacultyAssignments();
        } catch (error) {
            status.textContent = error.message;
        } finally {
            submit.disabled = false;
        }
    };
}

function initDirectory() {
    const root = document.getElementById("directory");
    const list = root.querySelector("#directoryList");
    const detail = root.querySelector("#directoryDetail");
    let revision = 0;

    async function showList(kind) {
        const current = ++revision;
        detail.replaceChildren();
        list.textContent = "Loading...";
        try {
            const records = await portalRequest("admin/" + kind);
            if (revision !== current) return;
            list.textContent = records.length ? "" : "No records found.";
            for (const row of records) {
                if (kind === "departments") {
                    list.append(profileDetails(row));
                    continue;
                }
                const button = document.createElement("button");
                button.className = "btn btn-outline";
                const id = row.student_id ?? row.staff_id;
                button.textContent = "#" + id + " " + (row.staff_name || row.first_name)
                    + " · " + (row.email || row.register_no || "No email");
                button.onclick = () => showAccount(kind, id, button);
                list.append(button);
            }
        } catch (error) {
            if (revision === current) list.textContent = error.message;
        }
    }

    async function showAccount(kind, id, button) {
        const current = ++revision;
        const path = "admin/" + kind + "/" + id;
        detail.textContent = "Loading...";
        try {
            const row = await portalRequest(path);
            if (current !== revision) return;
            const info = profileDetails(row);
            detail.replaceChildren(info);
            const edit = document.createElement("form");
            edit.className = "portal-edit";
            const names = kind === "staff" ? ["staff_name"] : ["first_name", "last_name"];
            for (const key of [...names, "email", "phone"]) {
                const label = document.createElement("label");
                label.textContent = key.replaceAll("_", " ");
                const input = document.createElement("input");
                input.type = key === "email" ? "email" : "text";
                input.name = key;
                input.value = row[key] ?? "";
                label.append(input);
                edit.append(label);
            }
            const save = document.createElement("button");
            save.className = "btn btn-primary";
            save.textContent = "Save changes";
            const message = document.createElement("p");
            message.setAttribute("role", "status");
            edit.append(save);
            detail.append(edit, message);
            edit.onsubmit = async event => {
                event.preventDefault();
                const changes = Object.fromEntries([...new FormData(edit)]
                    .filter(([key, value]) => value !== (row[key] ?? "")));
                if (!Object.keys(changes).length) {
                    message.textContent = "No changes.";
                    return;
                }
                try {
                    const updated = await portalRequest(path, {
                        method: "PATCH", headers: {"Content-Type":"application/json"},
                        body: JSON.stringify(changes)
                    });
                    Object.assign(row, updated);
                    info.replaceChildren(...profileDetails(row).children);
                    button.textContent = "#" + id + " " + (row.staff_name || row.first_name)
                        + " · " + (row.email || row.register_no || "No email");
                    message.textContent = "Changes saved.";
                } catch (error) {
                    message.textContent = error.message;
                }
            };
            if (kind !== "staff") return;
            const reset = document.createElement("form");
            reset.className = "portal-edit";
            reset.innerHTML = '<label>New staff password<input type="password" name="new_password" ' +
                'autocomplete="new-password" minlength="15" maxlength="128" required></label>' +
                '<button class="btn btn-outline">Reset password</button>';
            reset.onsubmit = async event => {
                event.preventDefault();
                if (!confirm("Reset password for staff #" + id + " (" + row.staff_name + ")?")) return;
                try {
                    const result = await portalRequest(path + "/reset-password", {
                        method: "POST", headers: {"Content-Type":"application/json"},
                        body: JSON.stringify(Object.fromEntries(new FormData(reset)))
                    });
                    message.textContent = result.message;
                } catch (error) {
                    message.textContent = error.message;
                } finally {
                    reset.reset();
                }
            };
            detail.append(reset);
        } catch (error) {
            if (revision === current) detail.textContent = error.message;
        }
    }
    root.querySelectorAll("[data-directory]").forEach(button => {
        button.onclick = () => showList(button.dataset.directory);
    });
    showList("students");
}
