

/* =========================================================
   GLOBAL USER DATA
 
  ========================================================= */

const USER_ROLE =
    window.USER_ROLE || "student";

const USER_DEPARTMENT =
    window.USER_DEPARTMENT || "";


/* =========================================================
   ROLE CONFIGURATION
   ========================================================= */

const roleConfig = {

    student: {
        label: "Student",

        defaultView: "std-dashboard",

        navigation: [
            {
                id: "std-dashboard",
                label: "Dashboard"
            },
            {
                id: "std-profile",
                label: "My Profile"
            },
            {
                id: "std-notes",
                label: "Notes"
            },
            {
                id: "std-assignments",
                label: "Assignments"
            },
            {
                id: "std-attendance",
                label: "Attendance"
            },
            {
                id: "std-documents",
                label: "Documents"
            },
            {
                id: "std-marks",
                label: "Marks"
            },
            {
                id: "std-announcements",
                label: "Announcements"
            },
            {
                id: "std-voice",
                label: "Student Voice"
            },
            {
                id: "std-leave",
                label: "Leave Application"
            }
        ]
    },

    representative: {
        label: "Representative",

        defaultView: "std-dashboard",

        navigation: [
            {
                id: "std-dashboard",
                label: "Dashboard"
            },
            {
                id: "std-notes",
                label: "Notes"
            },
            {
                id: "std-assignments",
                label: "Assignments"
            },
            {
                id: "std-attendance",
                label: "Attendance"
            },
            {
                id: "std-marks",
                label: "Marks"
            },
            {
                id: "std-announcements",
                label: "Announcements"
            },
            {
                id: "std-voice",
                label: "Student Voice"
            },
            {
                id: "std-leave",
                label: "Leave Application"
            }
        ]
    },

  
faculty: {
    label: "Faculty",

    defaultView: "faculty-dashboard",

    navigation: [
    {
        id: "faculty-dashboard",
        label: "Dashboard"
    },
    {
        id: "faculty-subject-attendance",
        label: "Subject Attendance"
    },
    {
        id: "faculty-leave-approval",
        label: "Leave Approval"
    },
    {
        id: "faculty-department-timetables",
        label: "Department Timetables"
    },
    {
        id: "faculty-marks",
        label: "Marks Entry"
    },
    {
        id: "faculty-assignments",
        label: "Assignments"
    },
    {
    id: "faculty-notes",
    label: "Notes"
},
{
    id: "faculty-notices",
    label: "Notices"
},
    {
    id: "faculty-student-voice",
    label: "Student Voice"
},
    {
        id: "faculty-my-class",
        label: "My Class",
        children: [
            {
                id: "faculty-attendance",
                label: "Overall Attendance"
            },
            {
                id: "faculty-documents",
                label: "Student Documents"
            },
            {
                id: "faculty-all-subject-marks",
                label: "All Subject Marks"
            }
        ]
    }
]
},

    admin: {
        label: "Admin",

        defaultView: "admin-dashboard",

        navigation: [
            {
                id: "admin-dashboard",
                label: "Dashboard"
            }
        ]
    }

};


/* =========================================================
   NORMALIZE ROLE
   ========================================================= */

function normalizeRole(role) {

    if (!role) {
        return "student";
    }

    role = String(role)
        .trim()
        .toLowerCase();

    if (role === "student") {
        return "student";
    }

    if (
        role === "representative" ||
        role === "rep" ||
        role === "class representative"
    ) {
        return "representative";
    }

    if (
        role === "faculty" ||
        role === "staff"
    ) {
        return "faculty";
    }

    if (role === "admin" ||
        role === "administrator") {
        return "admin";
    }

    return "student";
}


/* =========================================================
   CURRENT ROLE
   ========================================================= */

const currentRole =
    normalizeRole(USER_ROLE);

const currentRoleConfig =
    roleConfig[currentRole] ||
    roleConfig.student;


/* =========================================================
   ELEMENTS
   ========================================================= */

const navList =
    document.getElementById("navList");

const viewContainer =
    document.getElementById("viewContainer");

const pageTitle =
    document.getElementById("page-title");

const deptPill =
    document.getElementById("deptPill");

const userName =
    document.getElementById("userName");

const userRole =
    document.getElementById("userRole");

const userAvatar =
    document.getElementById("userAvatar");


/* =========================================================
   INITIAL USER DISPLAY
   ========================================================= */

if (userRole) {

    userRole.textContent =
        currentRoleConfig.label;

}


if (deptPill) {

    deptPill.textContent =
        USER_DEPARTMENT;

}


if (userName && userName.textContent.trim()) {

    const name =
        userName.textContent.trim();

    if (userAvatar) {

        userAvatar.textContent =
            name.charAt(0).toUpperCase();

    }

}


/* =========================================================
   NAVIGATION
   ========================================================= */

function renderNavigation() {
    if (!navList) {
        return;
    }

    navList.innerHTML = "";

    currentRoleConfig.navigation.forEach(item => {
        const li = document.createElement("li");

        // Normal navigation items
        if (!item.children) {
            const link = document.createElement("a");

            link.className = "nav-link";
            link.href = "#";
            link.textContent = item.label;
            link.dataset.view = item.id;

            link.addEventListener("click", function (event) {
                event.preventDefault();

                loadView(item.id, item.label, link);
            });

            li.appendChild(link);
        } else {
            // Expandable parent navigation
            const parentLink = document.createElement("a");
            const submenu = document.createElement("ul");

            parentLink.className = "nav-link nav-parent";
            parentLink.href = "#";
            parentLink.textContent = item.label;
            parentLink.setAttribute("aria-expanded", "false");

            submenu.className = "nav-submenu";
            submenu.hidden = true;

            parentLink.addEventListener("click", function (event) {
                event.preventDefault();

                const isExpanded =
                    parentLink.getAttribute("aria-expanded") === "true";

                parentLink.setAttribute(
                    "aria-expanded",
                    String(!isExpanded)
                );

                submenu.hidden = isExpanded;
                li.classList.toggle("submenu-open", !isExpanded);
            });

            item.children.forEach(child => {
                const childLi = document.createElement("li");
                const childLink = document.createElement("a");

                childLink.className = "nav-link nav-child";
                childLink.href = "#";
                childLink.textContent = child.label;
                childLink.dataset.view = child.id;

                childLink.addEventListener("click", function (event) {
                    event.preventDefault();

                    loadView(child.id, child.label, childLink);
                });

                childLi.appendChild(childLink);
                submenu.appendChild(childLi);
            });

            li.appendChild(parentLink);
            li.appendChild(submenu);
        }

        navList.appendChild(li);
    });
}

/* =========================================================
   ACTIVE NAVIGATION
   ========================================================= */

function setActiveNavigation(viewId) {

    if (!navList) {
        return;
    }

    const links =
        navList.querySelectorAll(".nav-link");

    links.forEach(link => {

        if (link.dataset.view === viewId) {

            link.classList.add("active");

        } else {

            link.classList.remove("active");

        }

    });

}


/* =========================================================
   LOAD VIEW
   ========================================================= */

function loadView(
    viewId,
    title,
    element
) {

    if (!viewContainer) {
        return;
    }
    if (window.PERIOD_ATTENDANCE_ENABLED && window.EduPeriodAttendance && !window.EduPeriodAttendance.canLeave()) return;


    if (pageTitle) {

        pageTitle.textContent =
            title;

    }


    setActiveNavigation(viewId);


    viewContainer.innerHTML =
        renderTemplate(
            viewId,
            USER_DEPARTMENT
        );
    if (viewId === "std-profile") loadOwnProfile();
    if (viewId === "admin-dashboard") initDirectory();
    if (viewId === "std-voice") {
        initStudentVoice();
    }
    if (viewId === "std-leave") {
        if (typeof window.loadLeaveApplicationHistory === "function") {
            window.loadLeaveApplicationHistory();
        } else {
            console.error(
                "loadLeaveApplicationHistory is not defined on window."
            );
        }
    }


if (viewId === "std-documents") {
    const fileInput = document.getElementById("documentFile");
    const fileName = document.getElementById("selectedFileName");
    const form = document.getElementById("studentDocumentForm");
    const message = document.getElementById("documentMessage");

    if (fileInput && fileName) {
        fileInput.addEventListener("change", function () {
            fileName.textContent = this.files.length
                ? "Selected file: " + this.files[0].name
                : "No file selected";
        });
    }

    if (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();

            const button = form.querySelector('button[type="submit"]');
            if (button.disabled) return;

            const formData = new FormData(form);
            const request = new XMLHttpRequest();
            request.open("POST", "/api/documents");
            request.responseType = "json";

            request.upload.onprogress = function (event) {
                if (event.lengthComputable && event.total) {
                    const percent = Math.floor(event.loaded * 100 / event.total);
                    message.textContent = percent === 100
                        ? "Saving document..."
                        : "Uploading document: " + percent + "%";
                }
            };

            request.onloadend = function () {
                button.disabled = false;
                const result = request.response;
                if (request.status !== 201 || !result) {
                    message.textContent = result?.error || "Upload failed. Please try again.";
                    return;
                }

                message.textContent = result.message || "Document uploaded successfully.";
                form.reset();
                fileName.textContent = "No file selected";
                loadStudentDocuments();
            };

            button.disabled = true;
            message.textContent = "Uploading document...";
            request.send(formData);
        });
    }

        loadStudentDocuments();
    }

    if (viewId === "std-dashboard") {
        loadTimetable();
        loadStudentSummary();
    }
    if (viewId === "std-announcements") {
        loadNotices();
    }

    /*
     * Existing student data loaders can
     * continue to run here if they are
     * already present in your project.
     */

    if (
        viewId === "std-notes" &&
        typeof loadStudentNotes === "function"
    ) {
        loadStudentNotes();
    }

    if (viewId === "std-marks") {
    loadStudentMarks();
}
    if (
        viewId === "std-assignments" &&
        typeof loadStudentAssignments === "function"
    ) {
        loadStudentAssignments();
    }

    if (viewId === "std-assignments") {
    loadMySubmissions();
}
        if (
        viewId === "std-attendance" &&
        typeof loadStudentAttendance === "function"
    ) {
        if (window.PERIOD_ATTENDANCE_ENABLED) window.EduPeriodAttendance.student(document.getElementById("attendanceContainer"));
        else loadStudentAttendance();
    }

    if (
        viewId === "faculty-marks" &&
        typeof loadFacultySubjects === "function"
    ) {
        loadFacultySubjects();
    }
    if (viewId === "faculty-all-subject-marks") {

    initAllSubjectMarks();

    const exportButton = document.getElementById("exportExcelBtn");

    if (exportButton) {
        exportButton.addEventListener("click", function () {

            const year = document.getElementById("allMarksYear").value;

            const semester = document.getElementById("allMarksSemester").value;

            const activeExam = document.querySelector(
                "#allMarksExamTabs .btn-primary"
            );

            const examType = activeExam?.dataset.exam || "First Internal";

            const params = new URLSearchParams({
                year,
                semester,
                exam_type: examType
            });

            window.location.href =
                `/api/faculty/class-marks/export?${params}`;
        });
    }
}


    if (viewId === "faculty-attendance" || viewId === "faculty-subject-attendance") {
        if (viewId === "faculty-subject-attendance" && window.PERIOD_ATTENDANCE_ENABLED) window.EduPeriodAttendance.faculty(document.getElementById("periodAttendanceContainer"));
        else initFacultyAttendance(viewId === "faculty-subject-attendance" ? "Subject" : "Overall");
    }
    if (viewId === "faculty-leave-approval") {
    loadFacultyLeaveApplications();
}
    if (viewId === "faculty-documents") {
    loadFacultyDocuments();
}
if (viewId === "faculty-notices") {
    initFacultyNotices();
}
if (viewId === "faculty-notes") {
    initFacultyNotes();
}
if (viewId === "faculty-student-voice") {
    initFacultyStudentVoice();
}
    if (viewId === "faculty-assignments") {
    initAssignmentCreation();
    loadAssignmentSubjects();
    loadFacultyAssignments();
    loadFacultySubmissionFilters();
}
    if (
    viewId === "faculty-dashboard" &&
    typeof loadFacultyTimetable === "function"
) {
    loadFacultyTimetable();
}

if (viewId === "faculty-department-timetables") {
    const yearSelect = document.getElementById(
        "departmentTimetableYear"
    );

    const semesterSelect = document.getElementById(
        "departmentTimetableSemester"
    );

    const sectionSelect = document.getElementById(
        "departmentTimetableSection"
    );

    if (yearSelect && semesterSelect && sectionSelect) {
        yearSelect.addEventListener("change", loadDepartmentTimetable);
        semesterSelect.addEventListener("change", loadDepartmentTimetable);
        sectionSelect.addEventListener("change", loadDepartmentTimetable);
    }
}


async function loadDepartmentTimetable() {
    const container=document.getElementById('departmentTimetableContainer');
    const year=document.getElementById('departmentTimetableYear')?.value;
    const sem=document.getElementById('departmentTimetableSemester')?.value;
    const section=document.getElementById('departmentTimetableSection')?.value;
    if(!container)return;
    if(!year||!sem||!section){container.dataset.timetableRequest=String(Number(container.dataset.timetableRequest||0)+1);container.textContent='Select a year, semester and section to view the timetable.';return;}
    return fetchAcademicTimetable(container,'/api/faculty/department-timetables','department',e=>Number(e.academic_year)===Number(year)&&Number(e.semester)===Number(sem)&&String(e.section).toUpperCase()===section.toUpperCase());
}

}
function initStudentVoice() {
    const feedbackForm = document.getElementById("student-feedback-form");
    const complaintForm = document.getElementById("student-complaint-form");
    const tabs = document.querySelectorAll("[data-voice-tab]");
    const message = document.getElementById("student-voice-message");

    if (!feedbackForm || !complaintForm || !message) return;

    tabs.forEach(tab => {
        tab.addEventListener("click", () => {
            const selectedTab = tab.dataset.voiceTab;

            document.querySelectorAll(".voice-panel").forEach(panel => {
                panel.hidden = true;
            });

            document.querySelectorAll(".voice-tab").forEach(button => {
                button.classList.remove("active");
            });

            const panel = document.getElementById(
                `voice-${selectedTab}-panel`
            );

            if (panel) panel.hidden = false;
            tab.classList.add("active");

            message.textContent = "";

            if (selectedTab === "history") {
                loadStudentVoiceHistory();
            }
        });
    });

    feedbackForm.addEventListener("submit", event => {
        event.preventDefault();
        submitStudentVoice(feedbackForm, "Feedback");
    });

    complaintForm.addEventListener("submit", event => {
        event.preventDefault();
        submitStudentVoice(complaintForm, "Complaint");
    });
}

async function submitStudentVoice(form, voiceType) {
    const message = document.getElementById("student-voice-message");
    const button = form.querySelector('button[type="submit"]');

    const data = Object.fromEntries(new FormData(form).entries());

    data.voice_type = voiceType;
    data.is_anonymous = form.querySelector(
        '[name="is_anonymous"]'
    ).checked;

    message.textContent = "Submitting...";
    button.disabled = true;

    try {
        const response = await fetch("/api/student-voice", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || result.error || "Submission failed.");
        }

        message.textContent =
            `${voiceType} submitted successfully!`;

        message.style.color = "green";
        form.reset();

        await loadStudentVoiceHistory();
    } catch (error) {
        message.textContent = error.message;
        message.style.color = "red";
    } finally {
        button.disabled = false;
    }
}

async function loadStudentVoiceHistory() {
    const container = document.getElementById("student-voice-history");

    if (!container) return;

    container.innerHTML = "<p>Loading submissions...</p>";

    try {
        const response = await fetch("/api/student-voice");
        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || result.error || "Could not load submissions.");
        }

        const submissions = Array.isArray(result)
            ? result
            : result.submissions || [];

        if (!submissions.length) {
            container.innerHTML = "<p>You have no submissions yet.</p>";
            return;
        }

        const escapeHTML = value => String(value ?? "").replace(
            /[&<>"']/g,
            char => ({
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            })[char]
        );

        container.innerHTML = submissions.map(item => `
            <article class="voice-submission">
                <h4>${escapeHTML(item.title)}</h4>
                <p><strong>Type:</strong> ${escapeHTML(item.voice_type)}</p>
                <p><strong>Category:</strong> ${escapeHTML(item.category)}</p>
                <p>${escapeHTML(item.description)}</p>
                <p><strong>Recipient:</strong> ${escapeHTML(item.target_audience)}</p>
                <p><strong>Status:</strong> ${escapeHTML(item.status)}</p>
                <p><strong>Date:</strong> ${
                    escapeHTML(item.created_at || "Not available")
                }</p>
            </article>
        `).join("");
    } catch (error) {
        container.innerHTML = `<p>${error.message}</p>`;
    }
}
/* =========================================================
   TEMPLATE RENDERING
   ========================================================= */

async function loadLeaveApplicationHistory() {
    const container = document.getElementById("leaveApplicationList");

    if (!container) return;

    container.innerHTML = `
        <p class="leave-history-loading">Loading applications...</p>
    `;

    try {
        const response = await fetch("/api/leave-applications", {
            method: "GET",
            credentials: "same-origin"
        });

        const applications = await response.json();

        if (!response.ok) {
            throw new Error(
                applications.error || "Unable to load applications."
            );
        }

        if (!Array.isArray(applications) || applications.length === 0) {
            container.innerHTML = `
                <div class="leave-history-placeholder">
                    <h4>No applications yet</h4>
                    <p>
                        Your submitted leave and OD applications
                        will appear here.
                    </p>
                </div>
            `;
            return;
        }

        // Sort newest submissions first
applications.sort((a, b) => {
    const dateA = new Date(a.applied_at).getTime();
    const dateB = new Date(b.applied_at).getTime();

    return dateB - dateA;
});

// Display numbers according to the sorted order
container.innerHTML = applications.map((item, index) => {
    const status = ["Pending", "Approved", "Rejected"]
        .includes(item.status)
        ? item.status
        : "Pending";

    const statusClass = status.toLowerCase();

    return `
        <article class="leave-history-item">
            <div class="leave-history-item-main">
                <div>
                    <h4>Application #${applications.length - index}</h4>
                    <p>
                        ${escapeLeaveText(item.from_date || "—")}
                        &ndash;
                        ${escapeLeaveText(item.to_date || "—")}
                    </p>
                </div>

                <span class="leave-status leave-status-${statusClass}">
                    ${status}
                </span>
            </div>

            <div class="leave-history-reason">
                <span>Reason</span>
                <p>${escapeLeaveText(item.reason || "Not provided")}</p>
            </div>

            <div class="leave-history-submitted">
                Submitted:
                ${escapeLeaveText(item.applied_at || "—")}
            </div>
        </article>
    `;
}).join("");

    } catch (error) {
        console.error("Leave history error:", error);

        container.innerHTML = `
            <div class="leave-history-error">
                Unable to load applications. Please refresh and try again.
            </div>
        `;
    }
}

function escapeLeaveText(value) {
    const element = document.createElement("span");
    element.textContent = String(value);
    return element.innerHTML;
}



async function loadFacultyLeaveApplications() {
    const message = document.getElementById(
        "facultyLeaveApplicationsMessage"
    );
    const container = document.getElementById(
        "facultyLeaveApplicationsList"
    );

    if (!message || !container) return;

    message.textContent = "Loading leave applications...";
    container.replaceChildren();

    try {
        const response = await fetch(
            "/api/faculty/leave-applications",
            {
                method: "GET",
                credentials: "same-origin"
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Unable to load applications."
            );
        }

        const applications = Array.isArray(data)
            ? data
            : (data.applications || []);

        const newSinceLastVisit = data.new_since_last_visit || 0;

        // Show the new-application count
        const summary = document.createElement("div");
        summary.className = "card";
        summary.style.cssText =
            "padding:16px;margin-bottom:16px;";

        summary.className = "leave-summary-card";

summary.innerHTML = `
    <div>
        <p class="leave-summary-label">
            New since your last visit
        </p>
        <p class="leave-summary-count">
            ${Number(newSinceLastVisit)}
        </p>
    </div>
`;

        container.appendChild(summary);

        if (!Array.isArray(applications) || applications.length === 0) {
            message.textContent = "No leave applications found.";
            return;
        }

        message.textContent =
            `${applications.length} application(s) found.`;

        // Group applications by submission date
        const groupedApplications = {};

        applications.forEach(item => {
            const submitted = item.applied_at || "";
            const date = submitted
                ? submitted.split(",")[0]
                : "Submission date unavailable";

            if (!groupedApplications[date]) {
                groupedApplications[date] = [];
            }

            groupedApplications[date].push(item);
        });

        Object.entries(groupedApplications).forEach(
            ([date, items]) => {
                const group = document.createElement("section");
group.className = "leave-date-group";

const heading = document.createElement("div");
heading.className = "leave-date-heading";

heading.innerHTML = `
    <h3 class="leave-date-title">
        ${escapeLeaveText(date)}
    </h3>
    <span class="leave-date-count">
        ${items.length} application${items.length === 1 ? "" : "s"}
    </span>
`;

group.appendChild(heading);

                items.forEach(item => {
                    const status = ["Pending", "Approved", "Rejected"]
                        .includes(item.status)
                        ? item.status
                        : "Pending";

                    const card = document.createElement("article");
                    card.className = "card";
                    card.style.cssText =
                        "padding:18px;margin-top:12px;";

                    card.className = "leave-application-card";

card.innerHTML = `
    <div class="leave-application-header">
        <div>
            <h4 class="leave-student-name">
                ${escapeLeaveText(item.student_name || "Unknown Student")}
            </h4>
            <p class="leave-register-number">
                Register No.: ${escapeLeaveText(item.register_no || "—")}
            </p>
        </div>

        <span class="leave-status-badge leave-status-${status.toLowerCase()}">
            ${escapeLeaveText(status)}
        </span>
    </div>

    <div class="leave-application-details">
        <div>
            <span class="leave-detail-label">Application type</span>
            <div class="leave-detail-value">
                ${escapeLeaveText(item.application_type || "Leave")}
            </div>
        </div>

        <div>
            <span class="leave-detail-label">Leave dates</span>
            <div class="leave-detail-value">
                ${escapeLeaveText(item.from_date || "—")}
                &ndash;
                ${escapeLeaveText(item.to_date || "—")}
            </div>
        </div>

        <div class="leave-application-reason">
            <span class="leave-detail-label">Reason</span>
            <div class="leave-detail-value">
                ${escapeLeaveText(item.reason || "Not provided")}
            </div>
        </div>

        <div class="leave-application-submitted">
            Submitted: ${escapeLeaveText(item.applied_at || "—")}
        </div>
    </div>

    ${
        status === "Pending"
            ? `
                <div class="leave-application-actions">
                    <button
                        type="button"
                        class="leave-action-button leave-action-approve"
                        data-leave-id="${Number(item.leave_id)}"
                        data-leave-status="Approved">
                        Approve
                    </button>

                    <button
                        type="button"
                        class="leave-action-button leave-action-reject"
                        data-leave-id="${Number(item.leave_id)}"
                        data-leave-status="Rejected">
                        Reject
                    </button>
                </div>
            `
            : ""
    }
`;

                    group.appendChild(card);
                });

                container.appendChild(group);
            }
        );

    } catch (error) {
        console.error("Leave applications loading error:", error);
        message.textContent =
            error.message || "Unable to load leave applications.";
    }
}



async function reviewFacultyLeaveApplication(leaveId, status) {
    const action = status === "Approved" ? "approve" : "reject";

    if (!window.confirm(`Are you sure you want to ${action} this application?`)) {
        return;
    }

    try {
        const response = await fetch(
            `/api/faculty/leave-applications/${leaveId}`,
            {
                method: "PATCH",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ status })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to update application."
            );
        }

        await loadFacultyLeaveApplications();

    } catch (error) {
        window.alert(
            error.message || "Unable to process the application."
        );
    }
}

document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-leave-status]");

    if (!button) return;

    const leaveId = Number(button.dataset.leaveId);
    const status = button.dataset.leaveStatus;

    if (!Number.isInteger(leaveId) || leaveId <= 0) return;
    if (!["Approved", "Rejected"].includes(status)) return;

    reviewFacultyLeaveApplication(leaveId, status);
});



function loadStudentSummary() {
    const title = viewContainer.querySelector(".dashboard-alert-title");
    const attendance = viewContainer.querySelector(".dashboard-summary-card .value");
    const due = viewContainer.querySelector(".dashboard-due-grid");

    async function update(path, element, render) {
        try {
            const response = await fetch(path);
            if (!response.ok) throw new Error("Request failed");
            render(await response.json());
        } catch {
            element.textContent = "Unable to load data.";
        }
    }

    update("/api/notices", title, notices => {
        title.textContent = notices[0]?.title || "No active announcements";
    });
    update("/api/attendance", attendance, data => {
        attendance.textContent = data.overall.total ? data.overall.percentage + "%" : "No records";
    });
    update("/api/assignments", due, assignments => {
        const today = new Date().setHours(0, 0, 0, 0);
        const upcoming = assignments.filter(item => item.due_date && Date.parse(item.due_date) >= today);
        due.textContent = upcoming.length ? "" : "No upcoming deadlines.";
        for (const item of upcoming) {
            const card = document.createElement("div");
            card.className = "card item-card";
            card.textContent = item.title + " · Due " + item.due_date;
            due.appendChild(card);
        }
    });
}

function renderTemplate(
    viewId,
    dept
) {

    /* =====================================================
       STUDENT DASHBOARD
       ===================================================== */

    if (viewId === "std-profile") {
        return '<section id="studentProfile" class="card" aria-live="polite">Loading profile...</section>';
    }
    if (viewId === "std-dashboard") {

        return `

            <!-- =============================================
                 IMPORTANT ANNOUNCEMENT
                 ============================================= -->

            <div
                class="dashboard-alert"
                onclick="
                    loadView(
                        'std-announcements',
                        'Announcements',
                        null
                    )
                "
                role="button"
                tabindex="0"
                title="Open Announcements"
            >

                <div class="dashboard-alert-icon">
                    !
                </div>


                <div class="dashboard-alert-content">

                    <div class="dashboard-alert-label">
                        Important Announcement
                    </div>


                    <div class="dashboard-alert-title">
                        Loading announcements...
                    </div>


                    <div class="dashboard-alert-meta">
                        ${escapeHTML(dept)} · Open Announcements to view the full details
                    </div>

                </div>


                <div class="dashboard-alert-arrow">
                    →
                </div>

            </div>


            <!-- =============================================
                 ATTENDANCE + CGPA
                 ============================================= -->

            <div class="dashboard-summary-grid">


                <!-- ATTENDANCE -->

                <div class="card dashboard-summary-card">

                    <div>

                        <h3>
                            Attendance
                        </h3>


                        <div class="value">
                            Loading...
                        </div>

                    </div>


                    <div class="dashboard-summary-note">
                        Overall attendance
                    </div>

                </div>


                <!-- CGPA -->

                <div class="card dashboard-summary-card">

                    <div>

                        <h3>
                            CGPA
                        </h3>


                        <div class="value">
                            Unavailable
                        </div>

                    </div>


                    <div class="dashboard-summary-note">
                        Current cumulative GPA
                    </div>

                </div>

            </div>


            <!-- =============================================
                 WEEKLY TIMETABLE
                 ============================================= -->

            <div class="section-title">

                <h3
                    style="
                        font-family:var(--font-display);
                        font-size:16px;
                    "
                >
                    Weekly Timetable
                </h3>

            </div>


            
<div class="dashboard-table-wrapper" id="timetableContainer">
    <p>Loading timetable...</p>
</div>



            <!-- =============================================
                 DUE WORKS
                 ============================================= -->

            <div class="section-title">

                <h3
                    style="
                        font-family:var(--font-display);
                        font-size:16px;
                    "
                >
                    Due Works
                </h3>

            </div>


            <div class="grid dashboard-due-grid">Loading assignments...</div>

        `;
    }


    /* =====================================================
       ANNOUNCEMENTS
       ===================================================== */

    if (viewId === "std-announcements") {
        return '<div id="noticesList" aria-live="polite"></div>';
    }


    /* =====================================================
       NOTES
       ===================================================== */

    if (viewId === "std-notes") {
        return `
            <div class="section-title">
                <h3>Notes</h3>
            </div>
            <div id="notesContainer">
                <p style="color:var(--muted);font-size:13px;">Loading notes...</p>
            </div>
        `;
    }


    /* =====================================================
       ASSIGNMENTS
       ===================================================== */

    if (viewId === "std-assignments") {
        return `
            <div class="section-title">
                <h3>Assignments</h3>
            </div>
            <div id="assignmentsContainer">
                <p style="color:var(--muted);font-size:13px;">Loading assignments...</p>
            </div>
    <div class="section-title" style="margin-top:28px;">
    <h3>My Submissions</h3>
</div>

<div id="mySubmissionsContainer">
    <p style="color:var(--muted);font-size:13px;">
        Loading submission history...
    </p>
</div>
        `;
    }


    /* =====================================================
       ATTENDANCE
       ===================================================== */

    if (viewId === "std-attendance") {
        return `
            <div class="section-title">
                <h3>Attendance</h3>
            </div>
            <div id="attendanceContainer">
                <p style="color:var(--muted);font-size:13px;">Loading attendance...</p>
            </div>
        `;
    }

       
    if (viewId === "std-documents") {
        return `
            <div class="section-title">
                <h3>My Documents</h3>
                <p style="color:var(--muted);font-size:13px;">
                    Upload and manage your documents.
                </p>
            </div>

            <div class="card" style="padding:20px;">
                <form id="studentDocumentForm">
                    <div style="margin-bottom:15px;">
                        <label for="documentName">Document Name</label>
                        <input
                            type="text"
                            id="documentName"
                            name="document_name"
                            placeholder="e.g. 12th Marksheet"
                            required
                        >
                    </div>

                    <div style="margin-bottom:15px;">
                        <label for="documentType">Document Type</label>
                        <select
                            id="documentType"
                            name="document_type"
                            required
                        >
                            <option value="">Select type</option>
                            <option value="Identity proof">Identity proof</option>
                            <option value="Academic record">Academic record</option>
                            <option value="Address proof">Address proof</option>
                            <option value="Other">Other</option>
                        </select>
                    </div>

                    <div style="margin-bottom:15px;">
                        <label for="documentFile">Choose Document</label>
                        <input
                            type="file"
                            id="documentFile"
                            name="document_file"
                            accept=".pdf,.jpg,.jpeg,.png"
                            required
                        >
                        <p id="selectedFileName"
   style="color:var(--muted);font-size:13px;">
    No file selected
</p>
                        <p style="color:var(--muted);font-size:12px;">
                            Accepted formats: PDF, JPG and PNG.
                        </p>
                    </div>

                    <button type="submit" class="btn btn-primary">
                        Upload Document
                    </button>

                    <p id="documentMessage" role="status"></p>
                </form>
            </div>

            <div class="section-title" style="margin-top:24px;">
                <h3>My Uploaded Documents</h3>
            </div>

            <div id="studentDocumentsContainer">
                <p style="color:var(--muted);font-size:13px;">
                    No documents loaded yet.
                </p>
            </div>
        `;
    }

    /* =====================================================
       MARKS
       ===================================================== */

    if (viewId === "std-marks") {
    return `
        <div class="section-title">
            <h3>My Marks</h3>
            <p style="color:var(--muted);font-size:13px;">
                View your published examination results.
            </p>
        </div>

        <div id="studentMarksContainer">
            <p style="color:var(--muted);font-size:13px;">
                Loading marks...
            </p>
        </div>
    `;
}

    /* =====================================================
       STUDENT VOICE
       ===================================================== */

    
if (viewId === "std-voice") {
    return `
        <div class="section-title">
            <h3>Student Voice</h3>
            <p>Share your feedback and raise concerns.</p>
        </div>

        <div class="student-voice-container">

            <div class="student-voice-tabs">
                <button class="voice-tab active" data-voice-tab="feedback">
                    Submit Feedback
                </button>

                <button class="voice-tab" data-voice-tab="complaint">
                    Raise Complaint
                </button>

                <button class="voice-tab" data-voice-tab="history">
                    My Submissions
                </button>
            </div>

            <div id="voice-feedback-panel" class="voice-panel">
                <form id="student-feedback-form">
                    <label for="feedback-category">Category</label>
                    <select id="feedback-category" name="category" required>
                        <option value="">Select category</option>
                        <option value="Teaching">Teaching</option>
                        <option value="Infrastructure">Infrastructure</option>
                        <option value="Academics">Academics</option>
                        <option value="Hostel">Hostel</option>
                        <option value="Other">Other</option>
                    </select>

                    <label for="feedback-title">Title</label>
                    <input
                        id="feedback-title"
                        name="title"
                        type="text"
                        maxlength="150"
                        placeholder="Enter a short title"
                        required
                    >

                    <label for="feedback-description">Feedback</label>
                    <textarea
                        id="feedback-description"
                        name="description"
                        rows="5"
                        placeholder="Write your feedback..."
                        required
                    ></textarea>

                    <label for="feedback-target">Send to</label>
                    <select id="feedback-target" name="target_audience" required>
                        <option value="">Select recipient</option>
                        <option value="Faculty">Faculty</option>
                        <option value="Class Advisor">Class Advisor</option>
                        <option value="Administration">Administration</option>
                    </select>

                    <label class="voice-anonymous-option">
                        <input
                            type="checkbox"
                            name="is_anonymous"
                            value="true"
                        >
                        Submit anonymously
                    </label>

                    <button type="submit" class="primary-btn">
                        Submit Feedback
                    </button>
                </form>
            </div>

            <div id="voice-complaint-panel" class="voice-panel" hidden>
                <form id="student-complaint-form">
                    <label for="complaint-category">Category</label>
                    <select id="complaint-category" name="category" required>
                        <option value="">Select category</option>
                        <option value="Teaching">Teaching</option>
                        <option value="Infrastructure">Infrastructure</option>
                        <option value="Academics">Academics</option>
                        <option value="Hostel">Hostel</option>
                        <option value="Other">Other</option>
                    </select>

                    <label for="complaint-title">Title</label>
                    <input
                        id="complaint-title"
                        name="title"
                        type="text"
                        maxlength="150"
                        placeholder="Enter a short title"
                        required
                    >

                    <label for="complaint-description">Complaint details</label>
                    <textarea
                        id="complaint-description"
                        name="description"
                        rows="5"
                        placeholder="Describe the issue..."
                        required
                    ></textarea>

                    <label for="complaint-target">Send to</label>
                    <select id="complaint-target" name="target_audience" required>
                        <option value="">Select recipient</option>
                        <option value="Faculty">Faculty</option>
                        <option value="Class Advisor">Class Advisor</option>
                        <option value="Administration">Administration</option>
                    </select>

                    <label class="voice-anonymous-option">
                        <input
                            type="checkbox"
                            name="is_anonymous"
                            value="true"
                        >
                        Submit anonymously
                    </label>

                    <button type="submit" class="primary-btn">
                        Submit Complaint
                    </button>
                </form>
            </div>

            <div id="voice-history-panel" class="voice-panel" hidden>
                <h4>My Submissions</h4>
                <div id="student-voice-history">
                    <p>Your submissions will appear here.</p>
                </div>
            </div>

            <p id="student-voice-message" role="status"></p>
        </div>
    `;
}



    /* =====================================================
       LEAVE APPLICATION
       ===================================================== */

    

if (viewId === "std-leave") {
    return `
        <div class="leave-page">

            <div class="leave-page-header">
                <div>
                    <h2>Leave Application</h2>
                    <p>Submit a request and manage your applications.</p>
                </div>
                <span class="leave-header-tag">STUDENT PORTAL</span>
            </div>

            <div class="leave-info-banner">
                <div class="leave-info-icon">i</div>
                <div>
                    <h4>Before you submit</h4>
                    <p>Check your dates and provide a clear reason.
                    Attach supporting documents when applicable.</p>
                </div>
            </div>

            <div class="leave-form-card">
                <div class="leave-card-heading">
                    <div>
                        <h3>New Application</h3>
                        <p>Enter the details for your request below.</p>
                    </div>
                    <span class="leave-required-note">
                        * Required fields
                    </span>
                </div>

                <form id="leaveApplicationForm">

                    <div class="leave-form-grid">

                        <div class="leave-field">
                            <label for="application_type">
                                Application Type <span>*</span>
                            </label>
                            <select id="application_type"
                                    name="application_type" required>
                                <option value="Leave">Leave</option>
                                <option value="OD">On Duty (OD)</option>
                                <option value="Other">Other</option>
                            </select>
                        </div>

                        <div class="leave-field">
                            <label for="from_date">
                                From Date <span>*</span>
                            </label>
                            <input type="date" id="from_date"
                                   name="from_date" required>
                        </div>

                        <div class="leave-field">
                            <label for="to_date">
                                To Date <span>*</span>
                            </label>
                            <input type="date" id="to_date"
                                   name="to_date" required>
                        </div>

                        <div class="leave-field leave-full-width">
                            <label for="reason">
                                Reason for Application <span>*</span>
                            </label>
                            <textarea id="reason" name="reason"
                                      rows="4" required
                                      placeholder="Explain the reason for your application..."></textarea>
                            <small>Provide enough detail for your application
                            to be reviewed.</small>
                        </div>

                        <div class="leave-field leave-full-width">
                            <label for="document">
                                Supporting Document
                            </label>
                            <input type="file" id="document"
                                   name="document"
                                   accept=".pdf,.jpg,.jpeg,.png">
                            <small>Optional. PDF, JPG, JPEG or PNG.</small>
                        </div>

                    </div>

                    <div id="leaveMessage"
                         class="leave-message"
                         role="status"></div>

                    <div class="leave-form-actions">
                        <button type="reset"
                                class="leave-btn-secondary">
                            Clear Form
                        </button>
                        <button type="submit"
                                class="leave-btn-primary">
                            Submit Application
                            <span aria-hidden="true">&rarr;</span>
                        </button>
                    </div>
                
                </form>
            </div>
            

            <div class="leave-history-card">
                <div class="leave-card-heading">
                    <div>
                        <h3>Application History</h3>
                        <p>Review the status of your submitted requests.</p>
                    </div>
                </div>

                <div id="leaveApplicationList">
    <p>Loading applications...</p>
</div>
            </div>

        </div>

    `;
    
    }




    /* =====================================================
       FACULTY DASHBOARD
       ===================================================== */

    
if (viewId === "faculty-dashboard") {
    return `
        <div class="section-title">
            <h3>Faculty Dashboard</h3>
        </div>

        <div class="section-title">
            <h3>My Teaching Timetable</h3>
        </div>

        <div class="dashboard-table-wrapper"
             id="facultyTimetableContainer">
            <p>Loading your timetable...</p>
        </div>
    `;
}
    if (viewId === "faculty-leave-approval") {
    return `
        <div class="section-title">
            <h3>Leave Approval</h3>
            <p style="color:var(--muted);font-size:13px;">
                Review student leave applications and approve or reject them.
            </p>
        </div>

        
<div class="leave-approval-page">
    <div class="leave-approval-panel">
        <div
            id="facultyLeaveApplicationsMessage"
            class="leave-approval-message"
            role="status"
        >
            Loading leave applications...
        </div>

        <div id="facultyLeaveApplicationsList"></div>
    </div>
</div>

    `;
}

    if (viewId === "faculty-marks") {
        return `
        <div class="marks-page">

            <div class="marks-page-header">
                <div>
                    <p class="marks-eyebrow">ACADEMIC MANAGEMENT</p>
                    <h2>Marks Entry</h2>
                    <p class="marks-subtitle">
                        Enter, review and manage student examination marks.
                    </p>
                </div>
                
            </div>

            
                


            <div class="marks-form-card">
                <div class="marks-card-heading">
                    <div>
                        <h3>Student Assessment</h3>
                        <p>Enter the details carefully before submitting.</p>
                    </div>
                    
                </div>

                
<form id="marksEntryForm">

    <div class="marks-form-grid">
        <div class="marks-field">
            <label for="marksSubject">Subject</label>
            <select id="marksSubject" name="subject_id" required>
                <option value="">Select subject</option>
            </select>

        </div>


<div class="marks-field">
    <label for="marksAcademicYear">Academic Year</label>
    <select id="marksAcademicYear" name="academic_year" required>
        <option value="">Select year</option>
        <option value="1">Year 1</option>
        <option value="2">Year 2</option>
        <option value="3">Year 3</option>
        <option value="4">Year 4</option>
    </select>
</div>


<div class="marks-field">
    <label for="marksSection">Section</label>
    <select id="marksSection" name="section" required>
        <option value="">Select section</option>
        <option value="A">Section A</option>
        <option value="B">Section B</option>
        <option value="C">Section C</option>
        <option value="D">Section D</option>
        <option value="E">Section E</option>
    </select>
</div>

        <div class="marks-field">
            <label for="marksExamType">Examination Type</label>
            <select id="marksExamType" name="exam_type" required>
                <option value="">Select examination</option>
                <option value="First Internal">First Internal</option>
                <option value="Second Internal">Second Internal</option>
                <option value="Third Internal">Third Internal</option>
                <option value="Semester Examination">Semester Examination</option>
                <option value="Practical Examination">Practical Examination</option>
                <option value="Assignment">Assignment</option>
            </select>
        </div>

        <div class="marks-field">
            <label for="marksMaximum">Maximum Marks</label>
            <input
                type="number"
                id="marksMaximum"
                name="maximum_marks"
                placeholder="e.g. 100"
                min="0.01"
                step="0.01"
                value="100"
                required
            >
        </div>
    </div>

    <div class="marks-register-header">
        <div>
            <h3>Class Marks Register</h3>
            <p>Enter marks for each student in the selected class.</p>
        </div>
        <span id="marksStudentCount">0 students</span>
    </div>

    <div class="marks-register-wrapper">
        <table class="marks-register-table">
            <thead>
                <tr>
                    <th scope="col">S.No.</th>
                    <th scope="col">Register Number</th>
                    <th scope="col">Student Name</th>
                    <th scope="col">Marks Obtained</th>
                    <th scope="col">Percentage</th>
                </tr>
            </thead>
            <tbody id="marksStudentsBody">
                <tr>
                    <td colspan="5">Select a subject to load students.</td>
                </tr>
            </tbody>
        </table>
    </div>

<div class="marks-form-footer">
    <p
        id="marksEntryMessage"
        role="status"
        aria-live="polite">
    </p>

    <button
        type="submit"
        id="publishMarksButton"
        class="marks-submit-btn">
        Publish Marks
    </button>
</div>

</form>

            </div>
        </div>
    `;
}


if (viewId === "faculty-documents") {
    return `
        <div class="section-title">
            <h3>Student Documents</h3>
            <p style="color:var(--muted);font-size:13px;">
                View documents submitted by students in your assigned advisor class.
            </p>
        </div>

        <div class="card" style="padding:20px;">
            <div id="facultyDocumentsMessage"
                 role="status"
                 style="margin-bottom:15px;">
                Loading student documents...
            </div>

            <div id="facultyDocumentsContainer"></div>
        </div>
    `;
}

if (viewId === "faculty-subject-attendance" && window.PERIOD_ATTENDANCE_ENABLED) {
    return '<div class="section-title"><h3>Subject Attendance</h3></div><div id="periodAttendanceContainer"></div>';
}
if (viewId === "faculty-attendance" || viewId === "faculty-subject-attendance") {
    return `
        <div class="section-title">
            <h3>${viewId === "faculty-subject-attendance" ? "Subject Attendance" : "Overall Class Attendance"}</h3>
            <p style="color:var(--muted);font-size:13px;">
                ${viewId === "faculty-subject-attendance" ? "Mark and review attendance for the subjects and classes you teach." : "Mark and review daily attendance for your assigned advisor classes."}
            </p>
        </div>

        <div class="card" style="padding:20px;">
            <div style="margin-bottom:20px;">
                <label for="attendanceType">Attendance Type</label>
                <select id="attendanceType" required>
                    <option value="">Select attendance type</option>
                    <option value="Overall">Overall Class Attendance</option>
                    <option value="Subject">Subject-wise Attendance</option>
                </select>
            </div>

            <div id="overallAttendanceFilters" style="display:none;">
                <h3>Class Advisor Attendance</h3>
                <p id="advisorClassInfo" style="color:var(--muted);"></p>
            </div>

            <div id="subjectAttendanceFilters" style="display:none;">
                <h3>Subject Attendance</h3>
                <div style="margin-bottom:15px;">
                    <label for="attendanceSubject">Select Subject</label>
                    <select id="attendanceSubject" required>
                        <option value="">Select a subject</option>
                    </select>
                </div>
            </div>

            <div style="margin-bottom:15px;">
                <label for="attendanceDate">Attendance Date</label>
                <input type="date" id="attendanceDate" required>
            </div>

            <button
                type="button"
                class="btn btn-primary"
                id="loadAttendanceStudents">
                Load Students
            </button>

            <div id="facultyAttendanceMessage"
                 role="status"
                 style="margin-top:12px;"></div>

            <div id="facultyAttendanceContainer"
                 style="margin-top:20px;">
                <p>Select an attendance type and date to continue.</p>
            </div>
        </div>
    `;
}


if (viewId === "faculty-assignments") {
    return `
        <div class="section-title">
            <h3>Assignments</h3>
            <p style="color:var(--muted);font-size:13px;">
                Upload and manage assignments for your assigned classes.
            </p>
        </div>

        <div class="card" style="padding:20px;">
            <h3>Upload Assignment</h3>

            <form id="facultyAssignmentForm">
                <div style="margin-bottom:15px;">
                    <label for="assignmentTitle">Assignment Title</label>
                    <input
                        type="text"
                        id="assignmentTitle"
                        name="title"
                        placeholder="Enter assignment title"
                        required
                    >
                </div>

                <div style="margin-bottom:15px;">
                    <label for="assignmentSubject">Subject</label>
                    <select id="assignmentSubject" name="subject_id" required>
                        <option value="">Select subject</option>
                    </select>
                </div>

                <div style="margin-bottom:15px;">
                    <label for="assignmentClass">Assigned class</label>
                    <select id="assignmentClass" required>
                        <option value="">Select a subject first</option>
                    </select>
                </div>
                <div style="margin-bottom:15px;">
                    <label for="assignmentDescription">Description</label>
                    <textarea id="assignmentDescription" name="description" required></textarea>
                </div>
                <div style="margin-bottom:15px;">
                    <label for="assignmentDueDate">Due Date</label>
                    <input
                        type="date"
                        id="assignmentDueDate"
                        name="due_date"
                        required
                    >
                </div>

                <div style="margin-bottom:15px;">
                    <label for="assignmentFile">Assignment File</label>
                    <input
                        type="file"
                        id="assignmentFile"
                        name="assignment_file"
                        accept=".pdf,.doc,.docx,.ppt,.pptx"
                        required
                    >
                </div>

                <button type="submit" class="btn btn-primary">
                    Upload Assignment
                </button>

                <p id="facultyAssignmentMessage" role="status"></p>
            </form>
        </div>

        <div class="section-title" style="margin-top:24px;">
            <h3>Uploaded Assignments</h3>
        </div>

        <div class="card" style="padding:16px;margin-bottom:20px;">
    <h3>Filter Student Submissions</h3>

    <label for="filterYear">Year</label>
    <select id="filterYear" class="form-control">
        <option value="">Select Year</option>
    </select>

    <label for="filterSection" style="margin-top:12px;">
        Section
    </label>
    <select id="filterSection" class="form-control">
        <option value="">Select Section</option>
    </select>

    <label for="filterSubject" style="margin-top:12px;">
        Subject
    </label>
    <select id="filterSubject" class="form-control">
        <option value="">Select Subject</option>
    </select>

    <label for="filterAssignment" style="margin-top:12px;">
        Assignment
    </label>
    <select id="filterAssignment" class="form-control">
        <option value="">Select Assignment</option>
    </select>

    <button
        type="button"
        class="btn btn-primary"
        style="margin-top:16px;"
        onclick="loadFacultySubmissions()">
        Show Submissions
    </button>
</div>


        <div id="facultyAssignmentsContainer">
    <p>Loading assignments...</p>
</div>

<div id="facultySubmissionsContainer" style="display:none;">
</div>
    `;
}

if (viewId === "faculty-my-class") {
    return `
        <div class="section-title">
            <h3>My Class</h3>
            <p style="color:var(--muted);font-size:13px;">
                Manage your class documents and subject marks.
            </p>
        </div>

        <div class="card" style="padding:20px;">
            <h4>Student Documents</h4>
            <p>View documents submitted by students in your assigned class.</p>
            <button
                class="btn btn-primary"
                onclick="setActiveView('faculty-documents')">
                View Student Documents
            </button>
        </div>

        <div class="card" style="padding:20px;margin-top:16px;">
            <h4>All Subject Marks</h4>
            <p>View marks across subjects for students in your assigned class.</p>
            <button
                class="btn btn-primary"
                onclick="setActiveView('faculty-all-subject-marks')">
                View All Subject Marks
            </button>
        </div>
    `;
}


if (viewId === "faculty-all-subject-marks") {
    return `
        <div class="marks-page">

            <div class="marks-page-header">
                <div>
                    <p class="marks-eyebrow">ACADEMIC MANAGEMENT</p>
                    <h2>All Subject Marks</h2>
                    <p class="marks-subtitle">
                        View and manage marks across all subjects for your assigned class.
                    </p>
                </div>
            </div>

            <!-- Filter Section -->
            <div class="card" style="padding:20px;">

                <div class="marks-form-grid">

                    <!-- Academic Year -->
                    <div class="marks-field">
                        <label for="allMarksYear">Academic Year</label>
                        <select id="allMarksYear">
                            <option value="1">Year 1</option>
                            <option value="2" selected>Year 2</option>
                            <option value="3">Year 3</option>
                            <option value="4">Year 4</option>
                        </select>
                    </div>

                    <!-- Semester -->
                    <div class="marks-field">
                        <label for="allMarksSemester">Semester</label>
                        <select id="allMarksSemester">
                            <option value="3">Semester 3</option>
                            <option value="4" selected>Semester 4</option>
                        </select>
                    </div>


                </div>

                <p style="color:var(--muted);font-size:13px;margin-top:12px;">
    Select the academic year and semester to view the class marks worksheet.
</p>

            </div>

            <!-- Examination Tabs -->
            <div class="card" style="padding:20px;margin-top:16px;">

                <div id="allMarksExamTabs" class="marks-exam-tabs">

                    <button type="button"
                        class="btn btn-primary"
                        data-exam="First Internal">
                        First Internal
                    </button>

                    <button type="button"
                        class="btn btn-secondary"
                        data-exam="Second Internal">
                        Second Internal
                    </button>

                    <button type="button"
                        class="btn btn-secondary"
                        data-exam="Third Internal">
                        Third Internal
                    </button>

                    <button type="button"
                        class="btn btn-secondary"
                        data-exam="Semester Examination">
                        Semester
                    </button>
                    <button id="exportExcelBtn" class="btn btn-success">
    Open in Microsoft Excel
</button>
                </div>

                <!-- Marks Worksheet -->
                <div id="allMarksWorksheet" style="margin-top:20px;">
                    <p style="color:var(--muted);">
                        Select an academic year and semester to load the worksheet.
                    </p>
                </div>

            </div>

        </div>
    `;
}

    /* =====================================================
       ADMIN DASHBOARD
       ===================================================== */
    
    if (viewId === "faculty-timetable") {
        return `
            <div class="section-title">
                <h3>My Timetable</h3>
            </div>

            <div class="dashboard-table-wrapper"
                 id="facultyTimetableContainer">
                <p>Loading your timetable...</p>
            </div>
        `;
    }

    if (viewId === "faculty-department-timetables") {
        return `
            <div class="section-title">
                <h3>Department Timetables</h3>
            </div>

            <div class="marks-form-grid">
                <div class="marks-field">
                    <label for="departmentTimetableYear">
                        Academic Year
                    </label>
                    <select id="departmentTimetableYear">
                        <option value="">Select year</option>
                        <option value="1">Year 1</option>
                        <option value="2">Year 2</option>
                        <option value="3">Year 3</option>
                        <option value="4">Year 4</option>
                    </select>
                </div>

                <div class="marks-field">
                    <label for="departmentTimetableSemester">
                        Semester
                    </label>
                    <select id="departmentTimetableSemester">
                        <option value="">Select semester</option>
                        <option value="1">Semester 1</option>
                        <option value="2">Semester 2</option>
                        <option value="3">Semester 3</option>
                        <option value="4">Semester 4</option>
                        <option value="5">Semester 5</option>
                        <option value="6">Semester 6</option>
                        <option value="7">Semester 7</option>
                        <option value="8">Semester 8</option>
                    </select>
                </div>

                <div class="marks-field">
                    <label for="departmentTimetableSection">
                        Section
                    </label>
                    <select id="departmentTimetableSection">
                        <option value="">Select section</option>
                        <option value="A">Section A</option>
                        <option value="B">Section B</option>
                        <option value="C">Section C</option>
                        <option value="D">Section D</option>
                        <option value="E">Section E</option>
                    </select>
                </div>
            </div>

            <div class="dashboard-table-wrapper"
                 id="departmentTimetableContainer">
                <p>Select a year, semester and section to view the timetable.</p>
            </div>
        `;
    }

    
    if (viewId === "admin-dashboard") {

        return `

            <div class="section-title">

                <h3>
                    Admin Dashboard
                </h3>

            </div>


            <section id="directory" class="card">
                <h4>Account directory</h4>
                <button class="btn btn-outline" data-directory="students">Students</button>
                <button class="btn btn-outline" data-directory="staff">Staff</button>
                <button class="btn btn-outline" data-directory="departments">Departments</button>
                <div id="directoryDetail"></div>
                <div id="directoryList"></div>
            </section>

        `;
    }
    if (viewId === "faculty-notices") {

    return `
        <div class="notices-page">

            <div class="notices-toolbar">

                <div class="notices-heading">
                    <span class="section-label">COMMUNICATION</span>
                    <h3>Notices</h3>
                    <p>
                        Create and manage notices for students
                        in your department.
                    </p>
                </div>

                <button
                    type="button"
                    class="notice-create-btn"
                    id="createNoticeBtn"
                >
                    <span>+</span>
                    Create Notice
                </button>

            </div>

            <div id="noticeFormContainer"></div>

            <div
                id="noticesList"
                class="notices-list"
            >
                <div class="notice-loading">
                    Loading notices...
                </div>
            </div>

        </div>
    `;
}
    if (viewId === "faculty-notes") {

    return `
        <div class="notices-page">

            <div class="notices-toolbar">

                <div class="notices-heading">
                    <span class="section-label">
                        ACADEMIC MATERIAL
                    </span>

                    <h3>Notes</h3>

                    <p>
                        Upload and manage study materials
                        for your assigned subjects.
                    </p>
                </div>

                <button
                    type="button"
                    class="notice-create-btn"
                    id="uploadNoteBtn"
                >
                    <span>+</span>
                    Upload Note
                </button>

            </div>

            <div id="noteFormContainer"></div>

            <div
                id="facultyNotesList"
                class="notices-list"
            >
                <div class="notice-loading">
                    Loading notes...
                </div>
            </div>

        </div>
    `;
}

if (viewId === "faculty-student-voice") {

    return `
        <div class="student-voice-staff-page">

            <div class="notices-toolbar">

                <div class="notices-heading">

                    <span class="section-label">
                        STUDENT COMMUNICATION
                    </span>

                    <h3>Student Voice</h3>

                    <p>
                        Review feedback and concerns submitted
                        by students in your department.
                    </p>

                </div>

            </div>

            <div
                id="facultyStudentVoiceList"
                class="faculty-voice-list"
            >
                <div class="notice-loading">
                    Loading student submissions...
                </div>
            </div>

        </div>
    `;
}

    /* =====================================================
       FALLBACK
       ===================================================== */

    return `

        <div class="empty-state">

            This page is not available yet.

        </div>

    `;
    
}

// Academic timetable: use stored period numbers/times, not a hard-coded bell schedule.
// Academic subject colour labels (v1).
function academicSubjectBadge(kind) {
    const lab = kind === 'Lab' || kind === 'Laboratory' || kind === 'Practical';
    const theory = kind === 'Theory';
    if (!lab && !theory) return null;
    const badge = document.createElement('span');
    badge.textContent = lab ? 'Laboratory' : 'Theory';
    badge.style.cssText = 'display:inline-block;padding:3px 8px;margin:4px 2px;border-radius:6px;font-size:11px;font-weight:700;line-height:1.4;white-space:normal;border:1px solid ' +
        (lab ? '#d6b8f1;background:#f1e9fc;color:#512680;' : '#b5d0fa;background:#eaf2ff;color:#173b70;');
    return badge;
}
// Academic timetable merged-session display (v1).
function academicSessionKey(entry) {
    if(entry.independent) return entry.subject_type==='Project'?'independent-project':null;
    // The imported plan uses G####-P# for periods of one teaching group.
    const match = /^(G\d+)-P\d+$/.exec(String(entry.session_ref || ''));
    if (!match || !entry.subject_type) return null;
    const members = (entry.classes || [entry]).map(m => JSON.stringify([
        m.department_id, m.academic_year, m.semester, m.section, m.subject_id
    ])).sort();
    return JSON.stringify([match[1], entry.subject_name, entry.subject_type,
        entry.staff_name, Boolean(entry.combined), entry.room_number || null, members]);
}
function academicPeriodCells(entries, day, periods) {
    const byPeriod = new Map(periods.map(p => [p, []]));
    for (const e of entries) {
        if (e.day_of_week === day && byPeriod.has(Number(e.period_number))) {
            byPeriod.get(Number(e.period_number)).push(e);
        }
    }
    const blocks = [];
    for (let i = 0; i < periods.length;) {
        const p = periods[i], items = byPeriod.get(p);
        const key = items.length === 1 ? academicSessionKey(items[0]) : null;
        let end = i;
        if (key !== null) {
            while (end + 1 < periods.length) {
                const next = byPeriod.get(periods[end + 1]);
                const previous = byPeriod.get(periods[end])[0];
                if (periods[end + 1] !== periods[end] + 1 || next.length !== 1 ||
                    academicSessionKey(next[0]) !== key || !previous.end_time ||
                    previous.end_time !== next[0].start_time) break;
                end++;
            }
        }
        blocks.push({period: p, span: end-i+1, items});
        i = end + 1;
    }
    return blocks;
}
// Independent semester project is a presentation block only. Only show it
// for the new week plan, after department/year/semester/section filtering.
function semesterProjectSlots(entries, days) {
    if (!entries.some(e=>String(e.session_ref||'').startsWith('WK4-'))) return [];
    const occupied = new Set(entries.map(e=>days.indexOf(e.day_of_week)*6+Number(e.period_number)-1));
    const subjects=new Map();
    for(const e of entries) {
        if(days.indexOf(e.day_of_week)<0 || days.indexOf(e.day_of_week)>4 ||
           !Number.isInteger(Number(e.period_number)) || e.period_number<1 || e.period_number>6) return [];
        const times=['09','10','11','13','14','15'];
        const h=times[e.period_number-1];
        if(e.start_time!==h+':00'||e.end_time!==(Number(h)+1)+':00') return [];
        subjects.set(e.subject_id,e.subject_type);
    }
    if(occupied.size!==entries.length || entries.length>26 ||
       [...subjects.values()].filter(t=>t==='Theory').length!==5 ||
       [...subjects.values()].filter(t=>t==='Lab').length!==3) return [];
    const free=Array.from({length:30},(_,i)=>29-i).filter(s=>!occupied.has(s));
    const selected=[];
    for(const s of free.filter(s=>[0,1,3,4].includes(s%6)&&free.includes(s+1))
                       .sort((a,b)=>Number(a%6<3)-Number(b%6<3)||b-a)) {
        if(selected.every(t=>Math.floor(t/6)!==Math.floor(s/6))) selected.push(s,s+1);
        if(selected.length===4) break;
    }
    for(const s of free) {
        if(selected.length===4) break;
        if(!selected.includes(s)) selected.push(s);
    }
    const study=free.filter(s=>!selected.includes(s));
    const tasks=new Map();
    const firstSlot=id=>Math.min(...entries.filter(e=>e.subject_id===id)
        .map(e=>days.indexOf(e.day_of_week)*6+Number(e.period_number)-1));
    for(const [id,type] of [...subjects].sort((a,b)=>firstSlot(a[0])-firstSlot(b[0]))) {
        if(type!=='Theory') continue;
        const lessons=entries.filter(e=>e.subject_id===id);
        const used=new Set(lessons.map(e=>days.indexOf(e.day_of_week)));
        for(let n=lessons.length;n<4;n++) {
            if(!study.length) return [];
            study.sort((a,b)=>Number(used.has(Math.floor(a/6)))-Number(used.has(Math.floor(b/6)))||a-b);
            const slot=study.shift();
            used.add(Math.floor(slot/6));
            tasks.set(slot,lessons[0].subject_name);
        }
    }
    if(study.length) return [];
    return selected.concat([...tasks.keys()]).map(s=>({
        day_of_week:days[Math.floor(s/6)], period_number:1+s%6,
        start_time:['09','10','11','13','14','15'][s%6]+':00',
        end_time:['10','11','12','14','15','16'][s%6]+':00',
        subject_name:tasks.get(s)||'Semester project',
        subject_type:tasks.has(s)?'Practice':'Project', independent:true
    }));
}
function renderAcademicTimetable(container, entries, mode) {
    if (!entries.length) { container.textContent = 'No timetable entries found.'; return; }
    const days = ['Monday','Tuesday','Wednesday','Thursday','Friday'];
    if(entries.some(e=>e.day_of_week==='Saturday')) days.push('Saturday');
    const projects=mode==='faculty' ? [] : semesterProjectSlots(entries,days);
    entries=entries.concat(projects);
    const periods = [...new Set(entries.map(e=>Number(e.period_number)))].filter(n=>Number.isInteger(n)&&n>0).sort((a,b)=>a-b);
    const table = document.createElement('table');
    table.className = 'dashboard-timetable faculty-weekly-timetable';
    if(projects.length) {
        const caption=table.createCaption();
        caption.textContent=(entries.length-projects.length)+' taught periods · 4 independent project periods'+
            (projects.length>4?' · '+(projects.length-4)+' practice periods':'')+' · Saturday off';
    }
    const head = table.createTHead().insertRow();
    function heading(row, value) { const el=document.createElement('th'); el.textContent=value; row.appendChild(el); return el; }
    heading(head, 'Day / Period');
    periods.forEach(p=>{
        const slots=entries.filter(e=>Number(e.period_number)===p);
        const times=[...new Set(slots.map(e=>`${e.start_time}–${e.end_time}`))];
        const th=heading(head, `P${p}`);
        if(times.length===1) {
            const label=document.createElement('small');label.textContent=times[0];label.style.display='block';th.appendChild(label);
        } else {
            for(const time of times) {
                const label=document.createElement('small');
                const matching=days.filter(day=>slots.some(e=>e.day_of_week===day&&`${e.start_time}–${e.end_time}`===time));
                label.textContent=`${matching.map(d=>d.slice(0,3)).join(', ')}: ${time}`;
                label.style.display='block';th.appendChild(label);
            }
        }
    });
    const body=table.createTBody();
    const line=(cell,tag,value)=>{const n=document.createElement(tag);n.textContent=value; n.style.display='block';cell.appendChild(n);};
    days.forEach(day=>{
        const row=body.insertRow();heading(row,day).scope='row';
        academicPeriodCells(entries,day,periods).forEach(block=>{
            const cell=row.insertCell();
            cell.colSpan=block.span;
            cell.style.verticalAlign='middle';
            block.items.forEach((e,i)=>{
                if(i)cell.appendChild(document.createElement('hr'));
                line(cell,'strong',e.subject_name||'Class');
                if(block.span>1) line(cell,'small','P'+block.period+'–P'+(block.period+block.span-1));
                if(e.independent) {
                    const project=e.subject_type==='Project';
                    cell.classList.add(project?'semester-project':'subject-practice');
                    line(cell,'small',project?'Independent · no attendance':'Independent practice · no attendance');
                    return;
                }
                const kindBadge=academicSubjectBadge(e.subject_type);
                if(kindBadge)cell.appendChild(kindBadge);
                if(e.combined)line(cell,'small','Combined lecture');
                if(mode==='faculty') {
                    const members=e.classes||[e];
                    const groups=new Map();
                    members.forEach(m=>{const k=`${m.department_code||m.department_id||''} · Year ${m.academic_year} · Sem ${m.semester}`;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(m.section);});
                    groups.forEach((sections,k)=>line(cell,'small',`${k} · ${[...new Set(sections)].sort().join(' & ')}`));
                } else if(e.staff_name) line(cell,'small',e.staff_name);
            });
        });
    });
    const wrapper=document.createElement('div');wrapper.className='faculty-timetable-scroll';wrapper.appendChild(table);container.replaceChildren(wrapper);
}
async function fetchAcademicTimetable(container, url, mode, filter) {
    if(!container)return;
    // A slow earlier filter response must not overwrite a newer choice.
    const token=String(Number(container.dataset.timetableRequest||0)+1);container.dataset.timetableRequest=token;
    container.textContent='Loading timetable...';
    try {
        const response=await fetch(url);
        if(!response.ok)throw new Error(`HTTP ${response.status}`);
        const entries=await response.json();
        if(container.dataset.timetableRequest!==token||!container.isConnected)return;
        renderAcademicTimetable(container,filter?entries.filter(filter):entries,mode);
    } catch(error) {
        if(container.dataset.timetableRequest===token)container.textContent='Unable to load timetable. Please try again.';
        console.error('Timetable loading error:',error);
    }
}
async function loadTimetable() {
    return fetchAcademicTimetable(document.getElementById('timetableContainer'),'/api/timetable','student');
}



async function loadFacultyTimetable() {
    return fetchAcademicTimetable(document.getElementById('facultyTimetableContainer'),'/api/faculty/timetable','faculty');
}



/* =========================================================
   INITIALIZE
   ========================================================= */

renderNavigation();


loadView(
    currentRoleConfig.defaultView,
    "Dashboard",
    null
);

async function loadStudentNotes() {

    const container = document.getElementById("notesContainer");

    if (!container) {
        return;
    }

    try {

        const response = await fetch("/api/notes");
        const data = await response.json();

        if (!response.ok) {

            container.innerHTML = `
                <p style="color:red;">
                    ${data.error || "Unable to load notes."}
                </p>
            `;

            return;
        }

        if (data.length === 0) {

            container.innerHTML = `
                <div class="empty-state">
                    No notes available for your department.
                </div>
            `;

            return;
        }

        container.innerHTML = `
            <div class="grid">

                ${data.map(note => `

                    <div class="card item-card">

                        <h4>${escapeHTML(note.title)}</h4>

                        <div class="meta">
                            ${escapeHTML(note.subject_name)}
                            -+ ${escapeHTML(note.subject_code)}
                            -+ Semester ${note.semester}
                        </div>

                        <p style="
                            color:var(--muted);
                            font-size:13px;
                            margin-top:10px;
                        ">
                            ${escapeHTML(note.description || "")}
                        </p>

                        ${
                            /^(https?:\/\/|\/[^/])/i.test(note.file_url || "")
                            ? `
                                <div style="margin-top:12px;">
                                    <a
                                        href="${escapeHTML(note.file_url)}"
                                        target="_blank"
                                        class="btn btn-outline"
                                    >
                                        View / Download
                                    </a>
                                </div>
                            `
                            : "Note download unavailable."
                        }

                        <div style="
                            color:var(--muted);
                            font-size:11px;
                            margin-top:10px;
                        ">
                            Uploaded: ${note.uploaded_at}
                        </div>

                    </div>

                `).join("")}

            </div>
        `;

    } catch (error) {

        console.error("Notes loading error:", error);

        container.innerHTML = `
            <p style="color:red;">
                Unable to connect to the server.
            </p>
        `;
    }
}


async function loadStudentDocuments() {
    const container = document.getElementById(
        "studentDocumentsContainer"
    );

    if (!container) return;

    container.textContent = "Loading documents...";

    try {
        const response = await fetch("/api/documents");
        const documents = await response.json();

        if (!response.ok) {
            throw new Error(
                documents.error || "Unable to load documents."
            );
        }

        if (documents.length === 0) {
            container.textContent = "No documents uploaded yet.";
            return;
        }

        
container.innerHTML = documents.map(doc => `
    <div class="card" style="padding:16px;margin-bottom:12px;">
        <h4>${escapeHTML(doc.document_name)}</h4>
        <p>Type: ${escapeHTML(doc.document_type)}</p>
        <p>File: ${escapeHTML(doc.original_filename)}</p>
        <p>Status: ${escapeHTML(doc.status)}</p>
        <p>Uploaded: ${doc.uploaded_at}</p>

        <a
            href="/api/documents/${doc.document_id}/download"
            class="btn btn-outline"
        >
            Download Document
        </a>
    </div>
`).join("");


    } catch (error) {
        console.error("Document loading error:", error);
        container.textContent = error.message;
    }
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, function (char) {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        };

        return entities[char];
    });
}

async function loadFacultyDocuments() {
    const message = document.getElementById("facultyDocumentsMessage");
    const container = document.getElementById("facultyDocumentsContainer");

    if (!message || !container) return;

    message.textContent = "Loading student documents...";
    container.innerHTML = "";

    try {
        const response = await fetch("/api/faculty/documents");
        const documents = await response.json();

        if (!response.ok) {
            throw new Error(
                documents.error || "Unable to load student documents."
            );
        }

        if (documents.length === 0) {
            message.textContent = "No documents found for your assigned class.";
            return;
        }

        message.textContent = `${documents.length} document(s) found.`;

        container.innerHTML = `
            <div style="overflow-x:auto;">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Register No.</th>
                            <th>Student Name</th>
                            <th>Document Name</th>
                            <th>Document Type</th>
                            <th>File</th>
                            <th>Status</th>
                            <th>Uploaded At</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${documents.map(doc => `
                            <tr>
                                <td>${escapeHTML(doc.register_no || "")}</td>
                                <td>${escapeHTML(doc.student_name || "")}</td>
                                <td>${escapeHTML(doc.document_name || "")}</td>
                                <td>${escapeHTML(doc.document_type || "")}</td>
                                <td>
    <a
        href="/api/faculty/documents/${doc.document_id}/view"
        target="_blank"
        rel="noopener noreferrer">
        View
    </a>
    |
    <a
        href="/api/faculty/documents/${doc.document_id}/download">
        Download
    </a>
</td>
                                <td>${escapeHTML(doc.status || "")}</td>
                                <td>${escapeHTML(doc.uploaded_at || "")}</td>

<td>
    ${
        doc.status === "Pending"
            ? `
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                    <button
                        type="button"
                        class="btn"
                        style="
                            background:#15803d;
                            color:#ffffff;
                            border:1px solid #15803d;
                            padding:8px 16px;
                            border-radius:6px;
                            font-weight:600;
                            cursor:pointer;
                        "
                        onclick="reviewFacultyDocument(${doc.document_id}, 'Accepted')">
                        Accept
                    </button>

                    <button
                        type="button"
                        class="btn"
                        style="
                            background:#ffffff;
                            color:#b91c1c;
                            border:1px solid #dc2626;
                            padding:8px 16px;
                            border-radius:6px;
                            font-weight:600;
                            cursor:pointer;
                        "
                        onclick="reviewFacultyDocument(${doc.document_id}, 'Rejected')">
                        Reject
                    </button>
                </div>
            `
            : `
                <span style="
                    display:inline-block;
                    padding:5px 10px;
                    border-radius:20px;
                    font-size:12px;
                    font-weight:600;
                    background:${doc.status === "Accepted" ? "#dcfce7" : "#fee2e2"};
                    color:${doc.status === "Accepted" ? "#166534" : "#991b1b"};
                ">
                    ${escapeHTML(doc.status || "")}
                </span>
            `
    }
</td>

                                    
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        `;
    } catch (error) {
        message.textContent = error.message || "Unable to load student documents.";
    }
}

async function reviewFacultyDocument(documentId, status) {
    const action = status === "Accepted" ? "accept" : "reject";

    const confirmed = window.confirm(
        `Are you sure you want to ${action} this document?`
    );

    if (!confirmed) return;

    try {
        const response = await fetch(
            `/api/faculty/documents/${documentId}/review`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ status })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to review document."
            );
        }

        alert(result.message);

        await loadFacultyDocuments();

    } catch (error) {
        alert(error.message || "Unable to review document.");
    }
}

async function loadStudentAssignments() {

    const container =
        document.getElementById("assignmentsContainer");

    if (!container) {
        console.error("assignmentsContainer not found");
        return;
    }

    try {

        const response =
            await fetch("/api/assignments");

        const data =
            await response.json();


        if (!response.ok) {

            container.innerHTML = `
                <p style="color:red;">
                    ${data.error || "Unable to load assignments."}
                </p>
            `;

            return;
        }

        if (data.length === 0) {

            container.innerHTML = `
                <div class="empty-state">
                    No assignments available for your department.
                </div>
            `;

            return;
        }

        container.innerHTML = `
            <div class="grid">

                ${data.map(assignment => `

                    <div class="card item-card">

                        <h4>${escapeHTML(assignment.title)}</h4>

                        <div class="meta">
                            ${escapeHTML(assignment.subject_name)}
                            -+ ${escapeHTML(assignment.subject_code)}
                            -+ Semester ${assignment.semester}
                        </div>

                        <p style="
                            color:var(--muted);
                            font-size:13px;
                            margin-top:10px;
                        ">
                            ${escapeHTML(assignment.description || "")}
                        </p>

                        <div style="
                            margin-top:12px;
                            color:var(--muted);
                            font-size:12px;
                        ">
                            Due: ${assignment.due_date}
                        </div>

                        ${
                            assignment.file_url
                            ? `
                                <div style="margin-top:12px;">
                                    <a
                                        href="${assignment.file_url}"
                                        target="_blank"
                                        class="btn btn-outline"
                                    >
                                        View / Download
                                    </a>
                                </div>
                            `
                            : ""
                        }
                    <div style="margin-top:12px;">
    <input
        type="file"
        id="submission-file-${assignment.assignment_id}"
        accept=".pdf,.doc,.docx,.ppt,.pptx"
        style="display:none;"
    >

    <button
        type="button"
        class="btn"
        onclick="chooseAssignmentFile(${assignment.assignment_id})"
    >
        Submit Assignment
    </button>

    <p
        id="submission-status-${assignment.assignment_id}"
        style="margin-top:8px;font-size:12px;color:var(--muted);"
    ></p>
</div>
                    </div>
                

                `).join("")}

            </div>
        
        `;
        
    } catch (error) {

        console.error(
            "Assignments loading error:",
            error
        );

        container.innerHTML = `
            <p style="color:red;">
                Unable to connect to the server.
            </p>
        `;
    }
}


/* =========================
   STUDENT ATTENDANCE
   ========================= */

async function loadStudentAttendance() {

    const container =
        document.getElementById("attendanceContainer");

    if (!container) {
        console.error("attendanceContainer not found");
        return;
    }

    try {

        const response =
            await fetch("/api/attendance");

        const data =
            await response.json();


        if (!response.ok) {

            container.innerHTML = `
                <p style="color:red;">
                    ${data.error || "Unable to load attendance."}
                </p>
            `;

            return;
        }

        if (data.records.length === 0) {

            container.innerHTML = `
                <div class="empty-state">
                    No attendance records available yet.
                </div>
            `;

            return;
        }

        container.innerHTML = `

            <div class="grid">

                <div class="card">
                    <h3>Overall Attendance</h3>
                    <div class="value">
                        ${data.overall.percentage}%
                    </div>
                </div>

                <div class="card">
                    <h3>Present Days</h3>
                    <div class="value">
                        ${data.overall.present}
                    </div>
                </div>

                <div class="card">
                    <h3>Total Classes</h3>
                    <div class="value">
                        ${data.overall.total}
                    </div>
                </div>

            </div>

            <h3 style="
                font-family:var(--font-display);
                font-size:16px;
                margin-top:24px;
            ">
                Subject-wise Attendance
            </h3>

            <table>

                <tr>
                    <th>Subject</th>
                    <th>Code</th>
                    <th>Present</th>
                    <th>Total</th>
                    <th>Percentage</th>
                </tr>

                ${data.subjects.map(subject => `

                    <tr>

                        <td>
                            ${escapeHTML(subject.subject_name)}
                        </td>

                        <td>
                            ${escapeHTML(subject.subject_code)}
                        </td>

                        <td>
                            ${subject.present}
                        </td>

                        <td>
                            ${subject.total}
                        </td>

                        <td>
                            ${subject.percentage}%
                        </td>

                    </tr>

                `).join("")}

            </table>

            <h3 style="
                font-family:var(--font-display);
                font-size:16px;
                margin-top:24px;
            ">
                Attendance History
            </h3>

            <table>

                <tr>
                    <th>Subject</th>
                    <th>Date</th>
                    <th>Status</th>
                </tr>

                ${data.records.map(record => `

                    <tr>

                        <td>
                            ${record.subject_name}
                            <div style="
                                color:var(--muted);
                                font-size:11px;
                            ">
                                ${record.subject_code}
                            </div>
                        </td>

                        <td>
                            ${record.date}
                        </td>

                        <td>
                            ${record.status}
                        </td>

                    </tr>

                `).join("")}

            </table>
        `;

    } catch (error) {

        console.error(
            "Attendance loading error:",
            error
        );

        container.innerHTML = `
            <p style="color:red;">
                Unable to connect to the server.
            </p>
        `;
    }
}


async function loadStudentMarks() {
    const container = document.getElementById(
        "studentMarksContainer"
    );

    if (!container) return;

    container.textContent = "Loading marks...";

    try {
        const response = await fetch("/api/student/marks");
        const marks = await response.json();

       if (!response.ok) {
            throw new Error(
                marks.error || "Unable to load marks."
            );
        }

        if (marks.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    No published marks are available yet.
                </div>
            `;
            return;
        }

        container.innerHTML = `
            <div style="overflow-x:auto;">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Subject</th>
                            <th>Subject Code</th>
                            <th>Examination</th>
                            <th>Marks Obtained</th>
                            <th>Percentage</th>
                            <th>Date</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${marks.map(mark => `
                            <tr>
                                <td>${escapeHTML(mark.subject_name)}</td>
                                <td>${escapeHTML(mark.subject_code)}</td>
                                <td>${escapeHTML(mark.exam_type)}</td>
                                <td>
                                    ${mark.marks_obtained}
                                    / ${mark.maximum_marks}
                                </td>
                                <td>${mark.percentage}%</td>
                                <td>${escapeHTML(mark.created_at)}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        `;
    } catch (error) {
        console.error("Student marks loading error:", error);

        container.textContent =
            error.message || "Unable to load marks.";
    }
}


async function loadFacultySubjects() {

    const subjectSelect = document.getElementById("marksSubject");

    if (!subjectSelect) {
        return;
    }

    subjectSelect.innerHTML = '<option value="">Loading subjects...</option>';

    try {
        const response = await fetch("/api/faculty/subjects");

        if (!response.ok) {
            throw new Error("Could not load subjects");
        }

        const subjects = await response.json();

        subjectSelect.innerHTML = '<option value="">Select subject</option>';

        if (subjects.length === 0) {
            subjectSelect.innerHTML = '<option value="">No assigned subjects</option>';
            return;
        }

        subjects.forEach(subject => {
            const option = document.createElement("option");
            option.value = subject.subject_id;
            option.dataset.semester = subject.semester ?? "";
            option.textContent =
                `${subject.subject_code} - ${subject.subject_name} (Semester ${subject.semester ?? "N/A"})`;

            subjectSelect.appendChild(option);
        });


    } catch (error) {
        console.error("Assignment subjects error:", error);

        subjectSelect.innerHTML =
            '<option value="">Failed to load subjects</option>';
    }
}



async function loadAssignmentSubjects() {
    const subjectSelect =
        document.getElementById("assignmentSubject");

    if (!subjectSelect) return;

    subjectSelect.innerHTML =
        '<option value="">Loading subjects...</option>';

    try {
        const response = await fetch("/api/faculty/subjects");
        const subjects = await response.json();

        if (!response.ok) {
            throw new Error(
                subjects.error || "Unable to load subjects."
            );
        }

        subjectSelect.innerHTML =
            '<option value="">Select subject</option>';

        if (subjects.length === 0) {
            subjectSelect.innerHTML =
                '<option value="">No assigned subjects</option>';
            return;
        }

        subjects.forEach(subject => {
            const option = document.createElement("option");
            option.value = subject.subject_id;
            option.textContent =
                `${subject.subject_code} - ${subject.subject_name}`;

            subjectSelect.appendChild(option);
        });

    } catch (error) {
        console.error("Assignment subjects error:", error);

        subjectSelect.innerHTML =
            '<option value="">Failed to load subjects</option>';
    }
}



async function loadFacultyAssignments() {
    const container = document.getElementById(
        "facultyAssignmentsContainer"
    );

    const assignmentSelect = document.getElementById(
        "filterAssignment"
    );

    if (!container || !assignmentSelect) return;

    const assignmentId = assignmentSelect.value;

    if (!assignmentId) {
        container.textContent = "Select an assignment to view it.";
        return;
    }

    container.textContent = "Loading assignment...";

    try {
        const subjectId = document.getElementById("filterSubject").value;

        const response = await fetch(
            `/api/faculty/subject-assignments/${subjectId}`
        );

        const assignments = await response.json();

        if (!response.ok) {
            throw new Error(
                assignments.error || "Unable to load assignment."
            );
        }

        const assignment = assignments.find(
            item => String(item.assignment_id) === String(assignmentId)
        );

        if (!assignment) {
            container.textContent = "Selected assignment not found.";
            return;
        }

        container.innerHTML = `
            <div class="card" style="padding:16px;margin-bottom:12px;">
                <h4>${escapeHTML(assignment.title)}</h4>
                <p>Subject: ${escapeHTML(assignment.subject_name || "N/A")}</p>
                <p>Due date: ${assignment.due_date || "N/A"}</p>
                ${
                    assignment.file_url
                        ? `<a href="${assignment.file_url}"
                              target="_blank"
                              rel="noopener noreferrer">
                              View / Download
                           </a>`
                        : "<p>No file link available.</p>"
                }
            </div>
        `;

    } catch (error) {
        console.error("Faculty assignment error:", error);
        container.textContent = error.message;
    }
}


async function loadFacultySubmissions() {
    const container = document.getElementById(
        "facultySubmissionsContainer"
    );

    const year = document.getElementById("filterYear").value;
    const section = document.getElementById("filterSection").value;
    const subjectId = document.getElementById("filterSubject").value;
    const assignmentId = document.getElementById("filterAssignment").value;

    if (!year || !section || !subjectId || !assignmentId) {
        alert("Please select Year, Section, Subject, and Assignment.");
        return;
    }

    container.style.display = "block";
    container.textContent = "Loading student submissions...";

    try {
        const params = new URLSearchParams({
            year,
            section,
            subject_id: subjectId,
            assignment_id: assignmentId
        });

        const response = await fetch(
            `/api/faculty/assignment-submissions?${params.toString()}`
        );

        const submissions = await response.json();

        if (!response.ok) {
            throw new Error(
                submissions.error || "Unable to load submissions."
            );
        }

        if (submissions.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    No submissions found for the selected filters.
                </div>
            `;
            return;
        }

        container.innerHTML = submissions.map(item => `
            <div class="card" style="padding:20px;margin-bottom:16px;">
                <h4>${escapeHTML(item.assignment_title)}</h4>

                <p>Subject: ${escapeHTML(item.subject_name || "")}</p>
                <p>Student: ${escapeHTML(item.student_name || "")}</p>
                <p>Register No.: ${escapeHTML(item.register_no || "")}</p>
                <p>File: ${escapeHTML(item.original_filename || "")}</p>
                <p>Submitted: ${escapeHTML(item.submitted_at || "")}</p>

                <p>
                    Status:
                    <span class="submission-status">
                        ${escapeHTML(item.status || "Submitted")}
                    </span>
                </p>

                <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:14px;">
                    <a
                        href="/api/assignment-submissions/${item.submission_id}/view"
                        class="btn btn-outline"
                        target="_blank"
                        rel="noopener noreferrer">
                        View Submission
                    </a>

                    <a
                        href="/api/assignment-submissions/${item.submission_id}/download"
                        class="btn btn-primary">
                        Download Submission
                    </a>
                </div>
            </div>
        `).join("");

    } catch (error) {
        console.error("Faculty submissions error:", error);
        container.textContent =
            error.message || "Unable to load student submissions.";
    }
}

async function loadFacultySubmissionFilters() {
    const yearSelect = document.getElementById("filterYear");
    const sectionSelect = document.getElementById("filterSection");
    const subjectSelect = document.getElementById("filterSubject");

    if (!yearSelect || !sectionSelect || !subjectSelect) return;

    try {
        const response = await fetch("/api/faculty/submission-filters");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load filters.");
        }

        yearSelect.innerHTML = `
            <option value="">Select Year</option>
            ${data.years.map(year =>
                `<option value="${year}">${year}</option>`
            ).join("")}
        `;

        sectionSelect.innerHTML = `
            <option value="">Select Section</option>
            ${data.sections.map(section =>
                `<option value="${section}">${section}</option>`
            ).join("")}
        `;

        subjectSelect.innerHTML = `
            <option value="">Select Subject</option>
            ${data.subjects.map(subject =>
                `<option value="${subject.subject_id}">
                    ${escapeHTML(subject.subject_name)}
                </option>`
            ).join("")}
        `;
        document.getElementById("filterAssignment").addEventListener(
    "change",
    loadFacultyAssignments
);

    } catch (error) {
        console.error("Faculty filter error:", error);
        yearSelect.innerHTML = `<option value="">Unable to load filters</option>`;
    }
    subjectSelect.addEventListener(
    "change",
    loadFacultyFilterAssignments
);
}

async function loadFacultyFilterAssignments() {
    const subjectSelect = document.getElementById("filterSubject");
    const assignmentSelect = document.getElementById("filterAssignment");

    if (!subjectSelect || !assignmentSelect) return;

    const subjectId = subjectSelect.value;

    assignmentSelect.innerHTML =
        '<option value="">Select Assignment</option>';

    if (!subjectId) return;

    try {
        const response = await fetch(
            `/api/faculty/subject-assignments/${subjectId}`
        );

        const assignments = await response.json();

        if (!response.ok) {
            throw new Error(
                assignments.error || "Unable to load assignments."
            );
        }

        assignmentSelect.innerHTML = `
            <option value="">Select Assignment</option>
            ${assignments.map(item => `
                <option value="${item.assignment_id}">
                    ${escapeHTML(item.title)}
                </option>
            `).join("")}
        `;

    } catch (error) {
        console.error("Assignment filter error:", error);
        assignmentSelect.innerHTML =
            '<option value="">Unable to load assignments</option>';
    }
}




async function chooseAssignmentFile(assignmentId) {
    const fileInput = document.getElementById(
        `submission-file-${assignmentId}`
    );

    if (!fileInput) {
        console.error("Submission file input not found.");
        return;
    }

    fileInput.click();

    fileInput.onchange = async function () {
        const file = fileInput.files[0];

        if (!file) return;

        const status = document.getElementById(
            `submission-status-${assignmentId}`
        );

        const allowedExtensions = [
            "pdf", "doc", "docx", "ppt", "pptx"
        ];

        const extension = file.name.split(".").pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            status.textContent =
                "Choose a PDF, DOC, DOCX, PPT or PPTX file.";
            fileInput.value = "";
            return;
        }

        const formData = new FormData();
        formData.append("assignment_id", assignmentId);
        formData.append("submission_file", file);

        status.textContent = "Uploading submission...";

        try {
            const response = await fetch(
                "/api/assignment-submissions",
                {
                    method: "POST",
                    body: formData
                }
            );

            const result = await response.json();

            if (!response.ok) {
                status.textContent =
                    result.error || "Submission failed.";
                return;
            }

            status.textContent =
                "Assignment submitted successfully.";

            fileInput.value = "";
            await loadMySubmissions();

        } catch (error) {
            console.error("Submission error:", error);
            status.textContent =
                "Unable to connect to the server.";
        }
    };
}


async function loadFacultyMarksStudents() {
    const subjectSelect = document.getElementById("marksSubject");
    const tbody = document.getElementById("marksStudentsBody");
    const count = document.getElementById("marksStudentCount");
    const message = document.getElementById("marksEntryMessage");

    const yearSelect = document.getElementById("marksAcademicYear");
    const sectionSelect = document.getElementById("marksSection");
    const examSelect = document.getElementById("marksExamType");
    const maximumInput = document.getElementById("marksMaximum");

    if (!subjectSelect || !tbody) return;

    const subjectId = subjectSelect.value;
    const academicYear = yearSelect?.value;
    const section = sectionSelect?.value;
    const examType = examSelect?.value;

    tbody.replaceChildren();

    if (!subjectId || !academicYear || !section || !examType) {
        const row = tbody.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 5;
        cell.textContent =
            "Select a subject, year, section and examination to load marks.";

        if (count) count.textContent = "0 students";
        if (message) message.textContent = "";

        return;
    }

    const loadingRow = tbody.insertRow();
    const loadingCell = loadingRow.insertCell();

    loadingCell.colSpan = 5;
    loadingCell.textContent = "Loading students and saved marks...";

    try {
        const semester = subjectSelect.selectedOptions[0].dataset.semester;
        if (!semester) throw new Error("The selected subject has no semester.");
        const params = new URLSearchParams({
            subject_id: subjectId,
            academic_year: academicYear,
            semester,
            section: section
        });

        const studentsResponse = await fetch(
            `/api/faculty/marks/students?${params}`
        );

        const students = await studentsResponse.json();

        if (!studentsResponse.ok) {
            throw new Error(
                students.error || "Unable to load students."
            );
        }

        const marksParams = new URLSearchParams({
            semester,
            subject_id: subjectId,
            academic_year: academicYear,
            section: section,
            exam_type: examType
        });

        const marksResponse = await fetch(
            `/api/faculty/marks/existing?${marksParams}`
        );

        const savedMarks = await marksResponse.json();

        if (!marksResponse.ok) {
            throw new Error(
                savedMarks.error || "Unable to load saved marks."
            );
        }

        const marksByStudent = new Map(
            savedMarks.map(mark => [
                Number(mark.student_id),
                mark
            ])
        );

        tbody.replaceChildren();

        if (count) {
            count.textContent =
                `${students.length} student${students.length === 1 ? "" : "s"}`;
        }

        const existingMarks = savedMarks[0];

        if (existingMarks && maximumInput) {
            maximumInput.value = existingMarks.maximum_marks;
        }

        if (students.length === 0) {
            const row = tbody.insertRow();
            const cell = row.insertCell();

            cell.colSpan = 5;
            cell.textContent = "No students found for this class.";

            return;
        }

        students.forEach((student, index) => {
            const row = tbody.insertRow();

            row.insertCell().textContent = index + 1;
            row.insertCell().textContent = student.register_no;
            row.insertCell().textContent = student.student_name;

            const marksCell = row.insertCell();
            const input = document.createElement("input");
            const savedMark = marksByStudent.get(
                Number(student.student_id)
            );

            input.type = "number";
            input.min = "0";
            input.step = "0.01";
            input.required = true;
            input.placeholder = "Enter marks";
            input.className = "marks-student-input";
            input.dataset.studentId = student.student_id;

            if (savedMark) {
                input.value = savedMark.marks_obtained;
                input.dataset.published = String(savedMark.is_published);
            } else {
                input.dataset.published = "false";
            }

            marksCell.appendChild(input);

            const percentageCell = row.insertCell();

            function updatePercentage() {
                const maximum = Number(maximumInput?.value);
                const obtained = Number(input.value);

                if (
                    input.value.trim() === "" ||
                    maximum <= 0 ||
                    obtained < 0 ||
                    obtained > maximum
                ) {
                    percentageCell.textContent = "—";
                    input.setCustomValidity(
                        obtained > maximum && maximum > 0
                            ? "Marks cannot exceed maximum marks."
                            : ""
                    );
                    return;
                }

                input.setCustomValidity("");

                percentageCell.textContent =
                    `${(obtained / maximum * 100).toFixed(1)}%`;
            }

            input.addEventListener("input", updatePercentage);
            maximumInput?.addEventListener("input", updatePercentage);

            updatePercentage();
        });

        if (message) {
            message.textContent = savedMarks.length
                ? `Loaded ${savedMarks.length} previously saved mark record(s).`
                : "";
        }

    } catch (error) {
        console.error("Marks register loading error:", error);

        tbody.replaceChildren();

        const row = tbody.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 5;
        cell.textContent = error.message ||
            "Unable to load students and marks.";

        if (count) count.textContent = "0 students";
    }
}

document.addEventListener("change", function (event) {
    if (
        event.target.id === "marksSubject" ||
        event.target.id === "marksAcademicYear" ||
        event.target.id === "marksSection" ||
        event.target.id === "marksExamType"
    ) {
        loadFacultyMarksStudents();
    }
});

async function loadMySubmissions() {
    const container = document.getElementById(
        "mySubmissionsContainer"
    );

    if (!container) return;

    container.textContent = "Loading submission history...";

    try {
        const response = await fetch("/api/assignment-submissions");
        const submissions = await response.json();

        if (!response.ok) {
            throw new Error(
                submissions.error || "Unable to load submissions."
            );
        }

        if (submissions.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    You haven't submitted any assignments yet.
                </div>
            `;
            return;
        }

        container.innerHTML = submissions.map(item => `
    <div class="card" style="padding:16px;margin-bottom:12px;">
        <h4>${escapeHTML(item.assignment_title)}</h4>

        <p style="margin-top:8px;">
            File: ${escapeHTML(item.original_filename)}
        </p>

        <p>
            Submitted: ${item.submitted_at}
        </p>

        <p>
            Status: ${escapeHTML(item.status)}
        </p>

        
<div style="display:flex;gap:10px;margin-top:10px;flex-wrap:wrap;">
    <a
        href="/api/assignment-submissions/${item.submission_id}/view"
        class="btn btn-outline"
        target="_blank"
        rel="noopener noreferrer">
        View Submission
    </a>

    <a
        href="/api/assignment-submissions/${item.submission_id}/download"
        class="btn btn-outline">
        Download Submission
    </a>
</div>

    </div>
`).join("");

    } catch (error) {
        console.error("Submission history error:", error);

        container.textContent =
            "Unable to load submission history. Please try again.";
    }
}


document.addEventListener("submit", async function (event) {
    if (event.target.id !== "marksEntryForm") return;

    event.preventDefault();

    const form = event.target;
    const message = document.getElementById("marksEntryMessage");
    const submitButton = form.querySelector('button[type="submit"]');

    const subjectId = document.getElementById("marksSubject").value;
    const academicYear = document.getElementById("marksAcademicYear").value;
    const section = document.getElementById("marksSection").value;
    const examType = document.getElementById("marksExamType").value;
    const maximumMarks = Number(
        document.getElementById("marksMaximum").value
    );

    const inputs = [
        ...document.querySelectorAll(".marks-student-input")
    ];

    if (!subjectId || !academicYear || !section || !examType) {
        message.textContent =
            "Select the subject, academic year, section and examination.";
        return;
    }

    if (!Number.isFinite(maximumMarks) || maximumMarks <= 0) {
        message.textContent = "Enter a valid maximum mark.";
        return;
    }

    if (inputs.length === 0) {
        message.textContent = "Load the students before publishing marks.";
        return;
    }

    const records = [];

    for (const input of inputs) {
        const obtained = Number(input.value);

        if (
            input.value.trim() === "" ||
            !Number.isFinite(obtained) ||
            obtained < 0 ||
            obtained > maximumMarks
        ) {
            input.setCustomValidity(
                obtained > maximumMarks
                    ? "Marks cannot exceed maximum marks."
                    : "Enter valid marks."
            );
            input.reportValidity();
            input.focus();
            message.textContent = "Enter valid marks for every student.";
            return;
        }

        input.setCustomValidity("");

        records.push({
            student_id: Number(input.dataset.studentId),
            marks_obtained: obtained
        });
    }

    const payload = {
        subject_id: Number(subjectId),
        semester: Number(document.getElementById("marksSubject").selectedOptions[0].dataset.semester),
        academic_year: Number(academicYear),
        section,
        exam_type: examType,
        maximum_marks: maximumMarks,
        records
    };

    try {
        submitButton.disabled = true;
        message.textContent = "Saving marks...";

        const saveResponse = await fetch("/api/faculty/marks", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const saveResult = await saveResponse.json();

        if (!saveResponse.ok) {
            throw new Error(
                saveResult.error || "Unable to save marks."
            );
        }

        message.textContent = "Marks saved. Publishing marks...";

        const publishResponse = await fetch(
            "/api/faculty/marks/publish",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    subject_id: Number(subjectId),
                    semester: payload.semester,
                    academic_year: Number(academicYear),
                    section,
                    exam_type: examType
                })
            }
        );

        const publishResult = await publishResponse.json();

        if (!publishResponse.ok) {
            throw new Error(
                publishResult.error ||
                "Marks were saved, but publishing failed."
            );
        }

        inputs.forEach(input => {
            input.dataset.published = "true";
        });

        message.textContent =
            `Marks published successfully for ${records.length} students.`;

    } catch (error) {
        console.error("Marks save/publish error:", error);
        message.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});


/* Separate faculty attendance modes */
function initFacultyAttendance(fixedType) {
    const type = document.getElementById('attendanceType');
    const subject = document.getElementById('attendanceSubject');
    const day = document.getElementById('attendanceDate');
    const load = document.getElementById('loadAttendanceStudents');
    const roster = document.getElementById('facultyAttendanceContainer');
    const message = document.getElementById('facultyAttendanceMessage');
    const overall = document.getElementById('overallAttendanceFilters');
    const subjectFilters = document.getElementById('subjectAttendanceFilters');
    if (!type || !subject || !day || !load || !roster || !message || !overall || !subjectFilters) return;
    const subjectKindLabel=document.createElement('div');
    subjectKindLabel.setAttribute('aria-live','polite');
    subject.after(subjectKindLabel);
    function updateSubjectKindLabel(){
        const badge=academicSubjectBadge(subject.selectedOptions[0]?.dataset.subjectKind);
        subjectKindLabel.replaceChildren();
        if(badge && type.value==='Subject')subjectKindLabel.appendChild(badge);
    }
    if (fixedType !== 'Overall' && fixedType !== 'Subject') return;
    // Retain the existing hidden select as internal state for request/export logic.
    type.parentElement.hidden = true;
    type.parentElement.style.display = 'none';
    type.required = false;
    const root = '/api/faculty/attendance/manage';
    const statuses = ['Present', 'Absent', 'OD'];
    const localToday = () => {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    };
    const parse = value => new Date(`${value}T12:00:00Z`);
    const firstOfMonth = value => parse(`${value.slice(0,7)}-01`);
    const fmt = (value, opts = {day:'numeric',month:'short',year:'numeric'}) => parse(value).toLocaleDateString('en-IN', {...opts,timeZone:'UTC'});
    let classes = [], epoch = 0, catalogEpoch = 0, historyEpoch = 0, busy = false;
    let selected = localToday(), month = firstOfMonth(selected), mode = 'day', rangeStart = null, rangeEnd = null;
    let recorded = new Set(), historyReady = false, historyError = '', rangeReport = null;
    let dirty = () => false, applyFilter = () => {};
    const el = (tag, text, css) => {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        if (css) node.style.cssText = css;
        return node;
    };
    const button = (text, handler, css) => {
        const b = el('button', text, css); b.type = 'button'; b.className = 'btn btn-outline';
        b.addEventListener('click', handler); return b;
    };
    const options = (select, prompt, items) => {
        select.replaceChildren(new Option(prompt, ''));
        for (const [value, label] of items) select.add(new Option(label, value));
    };
    function api(url, config) {
        return fetch(url, config).then(async response => {
            const result = await response.json().catch(() => ({}));
            if (!response.ok) throw new Error(result.error || `Request failed (${response.status}).`);
            return result;
        });
    }
    const field = el('div', undefined, 'margin-bottom:15px;');
    const classLabel = el('label', 'Assigned class'); classLabel.htmlFor = 'attendanceClass';
    const cls = el('select'); cls.id = 'attendanceClass';
    options(cls,'Select attendance type first',[]); field.append(classLabel,cls);
    day.parentElement.before(field);
    // A single calendar replaces the old date field, navigation, Load Students button and history panel.
    day.parentElement.hidden = true; day.parentElement.style.display = 'none'; day.required = false; day.value = selected;
    load.hidden = true; load.style.display = 'none';
    const calendar = el('section',undefined,'border:1px solid var(--border,#ddd);border-radius:12px;padding:14px;margin:12px 0;');
    calendar.setAttribute('aria-label','Attendance calendar');
    const title = el('h3','Attendance calendar','margin:0 0 12px;');
    const modeBar = el('div',undefined,'display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px;');
    const single = button('Single day',()=>setMode('day'));
    const range = button('Date range',()=>setMode('range'));
    const todayBtn = button('Today',()=>chooseToday());
    modeBar.append(single,range,todayBtn);
    const nav = el('div',undefined,'display:flex;align-items:center;justify-content:space-between;gap:8px;margin:8px 0;');
    const prev = button('‹',()=>moveMonth(-1),'padding:6px 12px;min-width:0;'); prev.setAttribute('aria-label','Previous month');
    const monthLabel = el('strong'); monthLabel.setAttribute('aria-live','polite');
    const next = button('›',()=>moveMonth(1),'padding:6px 12px;min-width:0;'); next.setAttribute('aria-label','Next month');
    nav.append(prev,monthLabel,next);
    const grid = el('div',undefined,'display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;');
    const legend = el('p','● Recorded attendance   ·   Plain date: not recorded','font-size:12px;margin:10px 0 4px;');
    const help = el('p',undefined,'font-size:13px;margin:6px 0 0;'); help.setAttribute('role','status');
    const historyNote = el('p',undefined,'font-size:12px;margin:5px 0 0;color:var(--muted,#666);'); historyNote.setAttribute('role','status');
    calendar.append(title,modeBar,nav,grid,legend,help,historyNote);
    field.after(calendar);
    const filterBar = el('div',undefined,'display:flex;gap:8px;align-items:flex-end;flex-wrap:wrap;margin:14px 0;');
    const searchField = el('div',undefined,'flex:1 1 200px;min-width:0;');
    const searchLabel = el('label','Find a student'); searchLabel.htmlFor = 'attendanceStudentSearch';
    const search = el('input'); search.type = 'search'; search.id = 'attendanceStudentSearch'; search.placeholder = 'Roll no. or student name'; search.maxLength = 100;
    search.style.cssText = 'width:100%;box-sizing:border-box;'; searchField.append(searchLabel,search);
    const clearSearch = button('Clear',()=>{search.value=''; filterChanged();});
    filterBar.append(searchField,clearSearch); calendar.after(filterBar);
    // One export toolbar. The existing monthly + cumulative workbook is still available via Entire history.
    const exportBar = el('div',undefined,'display:flex;flex-wrap:wrap;gap:8px;align-items:flex-end;margin:12px 0;');
    const exportField = el('div',undefined,'flex:1 1 180px;min-width:0;');
    const exportLabel = el('label','Export scope'); exportLabel.htmlFor='attendanceExportScope';
    const exportScope = el('select'); exportScope.id='attendanceExportScope';
    exportScope.add(new Option('Full workbook + selected period','selection')); exportScope.add(new Option('Entire class history','all'));
    exportScope.add(new Option('Daily sheet + correction history','daily'));
    exportScope.value='all';
    exportField.append(exportLabel,exportScope);
    const googleLink = el('a','Open in Google Sheets'); googleLink.className='btn btn-outline'; googleLink.target='_blank'; googleLink.rel='noopener noreferrer';
    const xlsxLink = el('a','Download .xlsx'); xlsxLink.className='btn btn-outline';
    const exportHint = el('small',undefined,'flex:1 0 100%;color:var(--muted,#666);');
    exportBar.append(exportField,googleLink,xlsxLink,exportHint); roster.after(exportBar);
    exportScope.addEventListener('change',updateExports);
    function chosenClass(){ return cls.value !== '' ? classes[Number(cls.value)] : null; }
    function paramsForClass(){
        const chosen = chosenClass(); if (!chosen || (type.value==='Subject' && !subject.value)) return null;
        const p = new URLSearchParams(chosen);
        if (type.value==='Subject') p.set('subject_id',subject.value);
        return p;
    }
    function updateExports(){
        const p = paramsForClass(), term = search.value.trim();
        const incomplete = mode==='range' && (!rangeStart || !rangeEnd);
        const dailyAvailable=mode==='day' && !term;
        exportScope.options[2].disabled=!dailyAvailable;
        if(exportScope.value==='daily'&&!dailyAvailable)exportScope.value='selection';
        let ready = Boolean(p) && !busy && (exportScope.value==='all' || !incomplete);
        exportBar.hidden = !p; exportBar.style.display = p ? 'flex' : 'none';
        if (ready){
            if (exportScope.value==='selection'){
                p.set('start_date',mode==='day'?selected:rangeStart); p.set('end_date',mode==='day'?selected:rangeEnd);
            }
            if (term) p.set('search',term);
            if(exportScope.value==='daily'){p.set('attendance_date',selected);googleLink.href=`${root}/google?${p}`;xlsxLink.href=`${root}/export?${p}`;}
            else {googleLink.href=`${root}/history/google?${p}`; xlsxLink.href=`${root}/history/export?${p}`;}
        } else {googleLink.removeAttribute('href');xlsxLink.removeAttribute('href');}
        for(const link of [googleLink,xlsxLink]){
            link.setAttribute('aria-disabled',String(!ready)); link.style.opacity=ready?'1':'0.45';
            link.tabIndex=ready?0:-1;
        }
        exportScope.disabled=busy;
        exportHint.textContent=(exportScope.value==='all'?'Cumulative attendance and full monthly tabs to date.':exportScope.value==='daily'?'Daily sheet with correction history.':'Full cumulative and monthly tabs, plus a Selected Period tab.') + (term?' Student filter applied.':' All students.') + ' Exports use saved records only.';
    }
    function matchStudent(row){
        const term=search.value.trim().toLocaleLowerCase();
        return !term || String(row.register_no||'').toLocaleLowerCase().includes(term) || String(row.student_name||'').toLocaleLowerCase().includes(term);
    }
    function filterChanged(){ applyFilter(); updateExports(); }
    search.addEventListener('input',filterChanged);
    function controls(){
        const has=Boolean(paramsForClass());
        type.disabled=true; subject.disabled=busy || type.value!=='Subject'; cls.disabled=busy || !classes.length;
        calendar.hidden=!has; calendar.style.display=has?'block':'none'; filterBar.hidden=!has; filterBar.style.display=has?'flex':'none';
        [single,range,todayBtn,prev,next,search,clearSearch].forEach(b=>b.disabled=busy || !has);
        for (const b of grid.querySelectorAll('button')) b.disabled=busy || b.dataset.future==='1';
        updateExports();
    }
    function canLeave(){ return !busy && (!dirty() || confirm('Discard unsaved attendance changes?')); }
    function clearRoster(text){
        epoch++; dirty=()=>false; applyFilter=()=>{}; rangeReport=null;
        roster.textContent=text; message.textContent=''; controls();
    }
    function resetHistory(){historyEpoch++; recorded=new Set(); historyReady=false; historyError='';}
    async function loadHistory(){
        const p=paramsForClass(); if(!p) return;
        const token=++historyEpoch;
        historyError=''; historyNote.textContent='Loading recorded dates…';
        try{
            const report=await api(`${root}/history?${p}`);
            if(token!==historyEpoch || !roster.isConnected) return;
            recorded=new Set(report.records.map(r=>r.date)); historyReady=true;
        }catch(e){if(token!==historyEpoch || !roster.isConnected)return;historyError=e.message;}
        drawCalendar();
    }
    function drawCalendar(){
        const now=localToday();
        monthLabel.textContent=month.toLocaleDateString('en-IN',{month:'long',year:'numeric',timeZone:'UTC'});
        single.setAttribute('aria-pressed',String(mode==='day')); range.setAttribute('aria-pressed',String(mode==='range'));
        single.className=mode==='day'?'btn btn-primary':'btn btn-outline'; range.className=mode==='range'?'btn btn-primary':'btn btn-outline';
        grid.replaceChildren();
        for(const name of ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'])grid.append(el('div',name,'font-size:11px;text-align:center;font-weight:600;padding:5px 0;'));
        for(let i=0;i<(month.getUTCDay()+6)%7;i++)grid.append(el('span'));
        const y=month.getUTCFullYear(),m=month.getUTCMonth(), last=new Date(Date.UTC(y,m+1,0)).getUTCDate();
        for(let d=1;d<=last;d++){
            const iso=`${String(y).padStart(4,'0')}-${String(m+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
            const has=recorded.has(iso), active=mode==='day'?selected===iso:rangeStart===iso||rangeEnd===iso;
            const inside=mode==='range'&&rangeStart&&rangeEnd&&iso>=rangeStart&&iso<=rangeEnd;
            const cell=button(String(d),()=>pickDate(iso),'min-width:0;min-height:42px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;padding:3px 0;border:1px solid transparent;border-radius:7px;font-size:13px;box-sizing:border-box;');
            cell.dataset.date=iso; cell.dataset.future=iso>now?'1':'0'; cell.disabled=busy||iso>now;
            cell.setAttribute('aria-label',`${fmt(iso)}${has?', attendance recorded':''}${iso===now?', today':''}`); cell.setAttribute('aria-pressed',String(Boolean(active||inside)));
            if(active){cell.style.background='#185c37';cell.style.color='#fff';cell.style.fontWeight='700';}
            else if(inside){cell.style.background='#e0f2e5';cell.style.color='#185c37';}
            else if(has){cell.style.background='#e9f7ee';cell.style.color='#185c37';}
            else {cell.style.background='transparent';cell.style.color='inherit';}
            if(iso===now)cell.style.border='1px solid #2563eb';
            if(iso>now)cell.style.opacity='0.38';
            if(has)cell.append(el('span',undefined,`height:5px;width:5px;border-radius:50%;background:${active?'white':'#16834b'};`));
            grid.append(cell);
        }
        help.textContent=mode==='day'?`Selected: ${fmt(selected)}${selected===now?' (Today)':''}`:!rangeStart?'Select a start date.':!rangeEnd?`Start: ${fmt(rangeStart)}. Now select the end date (up to 93 days).`:`${fmt(rangeStart)} – ${fmt(rangeEnd)}. Select another date to start a new range.`;
        historyNote.textContent=historyError?`Recorded-day indicators unavailable: ${historyError}`:historyReady?'':'Loading recorded dates…';
        controls();
    }
    function moveMonth(offset){if(busy)return;month.setUTCMonth(month.getUTCMonth()+offset);drawCalendar();}
    function setMode(value){
        if(mode===value || !canLeave())return;
        mode=value;rangeStart=rangeEnd=null;
        if(value==='day'){month=firstOfMonth(selected); drawCalendar(); loadSheet();}
        else {clearRoster('Select a start and end date on the calendar to view attendance.');drawCalendar();}
    }
    function chooseToday(){
        if(!canLeave())return; mode='day'; rangeStart=rangeEnd=null; selected=localToday(); day.value=selected; month=firstOfMonth(selected); drawCalendar(); loadSheet();
    }
    function pickDate(iso){
        if(iso>localToday()||busy)return;
        if(mode==='day'){
            if(iso===selected && roster.querySelector('table')) return;
            if(!canLeave())return;
            selected=iso;day.value=iso;drawCalendar();loadSheet();return;
        }
        if(!rangeStart||rangeEnd){rangeStart=iso;rangeEnd=null;clearRoster('Select the end date to view attendance.');drawCalendar();return;}
        const a=iso<rangeStart?iso:rangeStart,b=iso<rangeStart?rangeStart:iso;
        if((parse(b)-parse(a))/86400000>=93){message.textContent='Choose a range of no more than 93 days.';return;}
        rangeStart=a;rangeEnd=b;drawCalendar();loadRange();
    }
    function classSelected(){
        resetHistory();mode='day';rangeStart=rangeEnd=null;selected=localToday();day.value=selected;month=firstOfMonth(selected);
        search.value='';exportScope.value='selection';clearRoster('Select an assigned class to view attendance.');
        if(!paramsForClass())return;
        drawCalendar();loadHistory();loadSheet();
    }
    let lastType=type.value,lastSubject=subject.value,lastClass=cls.value;
    async function loadClasses(){
        resetHistory();classes=[];options(cls,'Loading assigned classes…',[]);lastClass='';clearRoster('Select an assigned class to view attendance.');
        const token=++catalogEpoch;
        if(!type.value || (type.value==='Subject'&&!subject.value)){options(cls,'Select attendance type and subject',[]);controls();return;}
        const q=new URLSearchParams();if(type.value==='Subject')q.set('subject_id',subject.value);
        try{
            const result=await api(`${root}/classes?${q}`);
            if(token!==catalogEpoch||!roster.isConnected)return;
            classes=result;options(cls,classes.length?'Select assigned class':'No assigned classes',classes.map((c,i)=>[String(i),`Year ${c.academic_year} | Section ${c.section} | Batch ${c.batch}`]));
            if(!classes.length)message.textContent='No authorized class for this attendance type.';
            if(classes.length===1){cls.value='0';lastClass='0';classSelected();}
        }catch(e){if(token!==catalogEpoch||!roster.isConnected)return;options(cls,'Unable to load classes',[]);message.textContent=e.message;}
        controls();
    }
    type.addEventListener('change',async()=>{
        if(!canLeave()){type.value=lastType;return;}lastType=type.value;resetHistory();catalogEpoch++;
        overall.style.display=type.value==='Overall'?'block':'none';subjectFilters.style.display=type.value==='Subject'?'block':'none';
        const info=document.getElementById('advisorClassInfo');if(info)info.textContent='Select an assigned class.';
        classes=[];options(cls,'Select assigned class',[]);lastClass='';options(subject,'Select subject',[]);lastSubject='';updateSubjectKindLabel();clearRoster('Select a class to view attendance.');
        if(type.value!=='Subject'){await loadClasses();return;}
        const token=++catalogEpoch;
        try{const subjects=await api('/api/faculty/attendance/subjects');if(token!==catalogEpoch||!roster.isConnected)return;options(subject,subjects.length?'Select subject':'No assigned subjects',subjects.map(s=>[String(s.subject_id),`${s.subject_name} | ${s.department_code || s.subject_code} | Sem ${s.semester}${s.subject_type ? " | " + s.subject_type : ""} (${s.subject_code})`]));
            const subjectKinds=new Map(subjects.map(s=>[String(s.subject_id),s.subject_type]));
            for(const option of subject.options){option.dataset.subjectKind=subjectKinds.get(option.value)||'';}
            updateSubjectKindLabel();}
        catch(e){if(token===catalogEpoch&&roster.isConnected)message.textContent=e.message;}
    });
    subject.addEventListener('change',()=>{if(!canLeave()){subject.value=lastSubject;updateSubjectKindLabel();return;}lastSubject=subject.value;updateSubjectKindLabel();loadClasses();});
    cls.addEventListener('change',()=>{if(!canLeave()){cls.value=lastClass;return;}lastClass=cls.value;classSelected();});
    function popup(text){
        if(typeof HTMLDialogElement==='undefined'){alert(text);return;}
        const dialog=el('dialog',undefined,'padding:24px;border:1px solid #999;border-radius:12px;max-width:90vw;');
        const close=button('OK',()=>dialog.close());close.className='btn btn-primary';
        dialog.addEventListener('close',()=>dialog.remove(),{once:true});dialog.append(el('h3',text),close);document.body.append(dialog);
        if(typeof dialog.showModal==='function')dialog.showModal();else{dialog.remove();alert(text);}
    }
    function newTable(labels){
        const table=el('table');table.className='data-table';table.style.cssText='width:100%;min-width:0;';
        const tr=table.createTHead().insertRow();for(const label of labels)tr.append(el('th',label,'white-space:normal;'));
        table.createTBody();return table;
    }
    function wrapped(table){const wrap=el('div',undefined,'overflow-x:auto;max-width:100%;');wrap.append(table);return wrap;}
    function studentCell(row){
        const cell=el('div');const profile=button(row.student_name,()=>{});profile.dataset.profileId=String(row.student_id);profile.style.cssText='padding:7px 10px;white-space:normal;';
        cell.append(profile);return cell;
    }
    function statusCell(cell,status){
        cell.textContent=status||'—';
        if(status==='Present')cell.style.color='#17613a';else if(status==='Absent')cell.style.color='#a22626';else if(status==='OD')cell.style.color='#1d4c87';
        if(status)cell.style.fontWeight='600';
    }
    async function loadSheet(){
        const p=paramsForClass();if(!p||busy||mode!=='day')return;
        const selection={...chosenClass(),attendance_date:selected};if(type.value==='Subject')selection.subject_id=Number(subject.value);
        clearRoster('Loading attendance…');const token=epoch;
        try{const data=await api(`${root}/sheet?${new URLSearchParams(selection)}`);if(token!==epoch||!roster.isConnected)return;renderDay(data,selection);}
        catch(e){if(token!==epoch||!roster.isConnected)return;roster.textContent='';message.textContent=e.message;}
    }
    function renderDay(data,selection){
        roster.replaceChildren();
        const heading=el('h3',`${fmt(selection.attendance_date)} · ${data.status}`);
        const summary=el('p',`${data.saved_count}/${data.total} recorded`,'font-weight:600;');
        const count=el('p',undefined,'font-size:12px;color:var(--muted,#666);');
        const table=newTable(['Register number','Student name','Attendance status']);
        const selects=[], rows=[];let editing=data.saved_count===0;
        for(const row of data.rows){
            const tr=table.tBodies[0].insertRow();tr.insertCell().textContent=row.register_no;tr.insertCell().append(studentCell(row));
            const select=el('select');select.setAttribute('aria-label',`Attendance for ${row.register_no}`);options(select,'Select status',statuses.map(s=>[s,s]));
            select.value=row.status||'';tr.insertCell().append(select);selects.push(select);rows.push({tr,row});
        }
        dirty=()=>editing&&selects.some((s,i)=>s.value!==(data.rows[i].status||''));
        const toolbar=el('div',undefined,'display:flex;gap:10px;flex-wrap:wrap;margin:15px 0;');
        const all=button('Mark all students present',()=>{
            if(search.value.trim()&&!confirm('Mark every student in this class present, including hidden students?'))return;
            selects.forEach(s=>s.value='Present');
        });
        const save=button('Upload Attendance',()=>saveChanges());save.className='btn btn-primary';
        const cancel=button('Cancel changes',()=>loadSheet());
        function editMode(){selects.forEach(s=>s.disabled=!editing||busy);all.hidden=!editing;all.disabled=busy;cancel.hidden=!editing;cancel.disabled=busy;save.disabled=busy;save.textContent=!editing?'Update Attendance':data.saved_count?'Save changes':'Upload Attendance';}
        applyFilter=()=>{
            let n=0;for(const {tr,row} of rows){const visible=matchStudent(row);tr.hidden=!visible;tr.style.display=visible?'':'none';if(visible)n++;}
            count.textContent=`Showing ${n} of ${rows.length} students.` + (search.value.trim()?' Saving still applies to the full class.':'');
        };
        async function saveChanges(){
            if(!editing){editing=true;editMode();return;}
            if(busy)return;
            if(selects.some(s=>!statuses.includes(s.value))){message.textContent='Select a status for every student, including any hidden by the search.';return;}
            const records=data.rows.map((r,i)=>({student_id:r.student_id,version:r.version,status:selects[i].value}));
            busy=true;controls();editMode();message.textContent='Saving attendance…';
            try{
                const result=await api(`${root}/sheet`,{method:data.saved_count?'PATCH':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...selection,records})});
                if(!roster.isConnected)return;
                dirty=()=>false;busy=false;controls();const refresh=loadSheet();const refreshedEpoch=epoch;loadHistory();await refresh;
                if(!roster.isConnected||epoch!==refreshedEpoch)return;message.textContent=result.message;popup(result.message);
            }catch(e){if(roster.isConnected)message.textContent=e.message;}
            finally{busy=false;controls();editMode();}
        }
        toolbar.append(all,save,cancel);roster.append(heading,summary,count,wrapped(table),toolbar);editMode();applyFilter();controls();
    }
    async function loadRange(){
        const p=paramsForClass();if(!p||!rangeStart||!rangeEnd||mode!=='range')return;
        p.set('start_date',rangeStart);p.set('end_date',rangeEnd);
        clearRoster('Loading attendance for selected range…');const token=epoch;
        try{const report=await api(`${root}/history?${p}`);if(token!==epoch||!roster.isConnected)return;rangeReport=report;renderRange();}
        catch(e){if(token!==epoch||!roster.isConnected)return;roster.textContent='';message.textContent=e.message;}
    }
    function renderRange(){
        if(!rangeReport)return;
        const report=rangeReport;roster.replaceChildren();
        roster.append(el('h3',`${fmt(rangeStart)} – ${fmt(rangeEnd)}`));
        const summary=el('p');const note=el('p','Blank dates are not absences. Range reports are read-only; select a single day to edit.','font-size:12px;color:var(--muted,#666);');
        const body=el('div');roster.append(summary,note,body);
        applyFilter=()=>{
            body.replaceChildren();
            const students=report.students.filter(matchStudent), ids=new Set(students.map(s=>s.student_id));
            const entries=report.records.filter(r=>ids.has(r.student_id));
            const dates=Array.from(new Set(report.records.map(r=>r.date))).sort();
            const counts={Present:0,Absent:0,OD:0};for(const r of entries)if(Object.hasOwn(counts,r.status))counts[r.status]++;
            summary.textContent=`${students.length} of ${report.students.length} students · ${entries.length} recorded · ${counts.Present} present · ${counts.Absent} absent · ${counts.OD} OD`;
            const invalid=entries.length-counts.Present-counts.Absent-counts.OD;if(invalid)summary.textContent+=` · ${invalid} invalid status record(s)`;
            if(!students.length){body.append(el('p','No students match this search.'));return;}
            if(!entries.length)body.append(el('p','No saved attendance for this selection.'));
            const byStudent=new Map(),byDay=new Map();for(const r of entries){if(!byStudent.has(r.student_id))byStudent.set(r.student_id,[]);byStudent.get(r.student_id).push(r);byDay.set(`${r.student_id}|${r.date}`,r.status);}
            const totals=newTable(['Roll no. / Name','Recorded','Present','Absent','OD','Att. %']);
            for(const s of students){
                const rs=byStudent.get(s.student_id)||[], row=totals.tBodies[0].insertRow();const ident=row.insertCell();ident.append(studentCell(s),el('small',s.register_no,'display:block;margin-top:4px;'));
                const p=rs.filter(r=>r.status==='Present').length,a=rs.filter(r=>r.status==='Absent').length,o=rs.filter(r=>r.status==='OD').length;
                for(const value of [rs.length,p,a,o,rs.length?`${(100*p/rs.length).toFixed(1)}%`:'—'])row.insertCell().textContent=String(value);
            }
            body.append(wrapped(totals));
            if(dates.length){
                const detail=el('details',undefined,'margin-top:16px;');detail.append(el('summary','View day-by-day attendance','cursor:pointer;font-weight:600;'));
                const matrix=newTable(['Roll no. / Name',...dates.map(d=>fmt(d,{day:'numeric',month:'short',year:'2-digit'}))]);matrix.style.minWidth=`${Math.max(400,180+dates.length*90)}px`;
                for(const s of students){const row=matrix.tBodies[0].insertRow();row.insertCell().textContent=`${s.register_no} · ${s.student_name}`;for(const d of dates)statusCell(row.insertCell(),byDay.get(`${s.student_id}|${d}`));}
                detail.append(wrapped(matrix));body.append(detail);
            }
        };applyFilter();controls();
    }
    clearRoster(fixedType === 'Subject' ? 'Select a subject and assigned class to begin.' : 'Select an assigned class to begin.');
    type.value = fixedType;
    type.dispatchEvent(new Event('change'));
    controls();
}

document.addEventListener("submit", async function (event) {
    if (event.target.id !== "leaveApplicationForm") return;

    event.preventDefault();

    const form = event.target;
    const message = document.getElementById("leaveMessage");
    const submitButton = form.querySelector(
        'button[type="submit"]'
    );

    if (!message || !submitButton) return;

    const fromDate = form.elements.from_date.value;
    const toDate = form.elements.to_date.value;

    if (toDate < fromDate) {
        message.textContent = "End date cannot be before start date.";
        return;
    }

    const formData = new FormData(form);

    submitButton.disabled = true;
    message.textContent = "Submitting application...";

    try {
        const response = await fetch("/api/leave-applications", {
            method: "POST",
            credentials: "same-origin",
            body: formData
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to submit application."
            );
        }

        message.textContent =
            `${result.message} Status: ${result.status}`;

        form.reset();

        if (typeof window.loadLeaveApplicationHistory === "function") {
            await window.loadLeaveApplicationHistory();
        } else {
            console.error("Leave history function is not available globally.");
        }

    } catch (error) {
        message.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});


async function initAllSubjectMarks() {
    const worksheet = document.getElementById("allMarksWorksheet");

    if (!worksheet) {
        console.error("All marks worksheet element not found.");
        return;
    }

    const year = document.getElementById("allMarksYear")?.value || "2";

    const activeExam = document.querySelector(
        "#allMarksExamTabs .btn-primary"
    );

    const examType = activeExam?.dataset.exam || "First Internal";


    const semesterMap = {
        1: [1, 2],
        2: [3, 4],
        3: [5, 6],
        4: [7, 8]
    };

    const semesterSelect = document.getElementById("allMarksSemester");
    const availableSemesters = semesterMap[year];

    if (!availableSemesters) {
        worksheet.textContent = "Invalid academic year.";
        return;
    }

    const previousSemester = semesterSelect?.value;

    if (semesterSelect) {
        semesterSelect.innerHTML = availableSemesters
            .map(sem => `<option value="${sem}">Semester ${sem}</option>`)
            .join("");

        semesterSelect.value = availableSemesters.includes(
            Number(previousSemester)
        )
            ? previousSemester
            : String(availableSemesters[0]);
    }

    const semester = semesterSelect?.value || availableSemesters[0];

    worksheet.innerHTML = "<p>Loading class marks...</p>";

    try {
        const classesResponse = await fetch("/api/faculty/attendance/classes");
        if (!classesResponse.ok) throw new Error("Unable to load assigned class.");
        const [advisor] = await classesResponse.json();
        if (!advisor) {
            worksheet.textContent = "No class advisor assignment found.";
            return;
        }
        const params = new URLSearchParams({
            batch: advisor.batch,
            year,
            semester,
            exam_type: examType
        });

        const response = await fetch(
            `/api/faculty/class-marks?${params}`
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to load class marks."
            );
        }

        const { students, subjects, marks } = result;

        if (!students?.length || !subjects?.length) {
            worksheet.textContent = "No students or subjects found.";
            return;
        }

        // Store marks using student ID and subject ID.
        const marksMap = {};

        marks.forEach(mark => {
            marksMap[`${mark.student_id}-${mark.subject_id}`] =
                mark.marks_obtained;
        });

        // Prepare spreadsheet rows.
        const spreadsheetData = students.map(student => {
            const row = [
                student.register_no,
                student.student_name
            ];

            subjects.forEach(subject => {
                const value = marksMap[
                    `${student.student_id}-${subject.subject_id}`
                ];

                row.push(value ?? "");
            });

            return row;
        });

        // Prepare spreadsheet columns.
        const spreadsheetColumns = [
            {
                type: "text",
                title: "Register Number",
                width: 150,
                readOnly: true
            },
            {
                type: "text",
                title: "Student Name",
                width: 200,
                readOnly: true
            },
            ...subjects.map(subject => ({
                type: "numeric",
                title: `${subject.subject_code || ""} - ${subject.subject_name}`,
                width: 180
            }))
        ];

        // Clear the previous spreadsheet.
        worksheet.innerHTML = "";

        // Create the spreadsheet.
        jspreadsheet(worksheet, {
            worksheets: [
                {
                    data: spreadsheetData,
                    columns: spreadsheetColumns,
                    minDimensions: [
                        spreadsheetColumns.length,
                        students.length
                    ],
                    tableOverflow: true,
                    tableHeight: "450px",
                    columnSorting: false
                }
            ]
        });

    } catch (error) {
        console.error("Error loading class marks:", error);
        worksheet.textContent = error.message;
    }
}
// Handle examination tab clicks (works with dynamically loaded pages)
document.addEventListener("click", function (event) {
    const button = event.target.closest(
        "#allMarksExamTabs [data-exam]"
    );

    if (!button) return;

    document.querySelectorAll("#allMarksExamTabs [data-exam]")
        .forEach(tab => {
            tab.classList.remove("btn-primary");
            tab.classList.add("btn-secondary");
        });

    button.classList.remove("btn-secondary");
    button.classList.add("btn-primary");

    initAllSubjectMarks();
});

// Handle academic year and semester changes
document.addEventListener("change", function (event) {
    if (
        event.target.id === "allMarksYear" ||
        event.target.id === "allMarksSemester"
    ) {
        initAllSubjectMarks();
    }
});
/* =========================================================
   FACULTY NOTICES
   ========================================================= */

function initFacultyNotices() {

    const createButton =
        document.getElementById("createNoticeBtn");

    if (createButton) {
        createButton.addEventListener(
            "click",
            showNoticeForm
        );
    }

    loadNotices();
}


function showNoticeForm() {

    const formContainer =
        document.getElementById(
            "noticeFormContainer"
        );

    if (!formContainer) {
        return;
    }

    formContainer.innerHTML = `
    <div class="notice-form-panel">

        <div class="notice-form-header">
            <div>
                <span class="section-label">
                    NEW NOTICE
                </span>

                <h3>Create a Notice</h3>

                <p>
                    This notice will be shared with students
                    in your department.
                </p>
            </div>

            <button
                type="button"
                class="notice-close-btn"
                id="cancelNoticeBtn"
                aria-label="Close"
            >
                ×
            </button>
        </div>

        <form id="noticeForm" class="notice-form">

            <div class="notice-field">
                <label for="noticeTitle">
                    Notice Title
                </label>

                <input
                    type="text"
                    id="noticeTitle"
                    placeholder="Enter a clear notice title"
                    required
                >
            </div>

            <div class="notice-field">
                <label for="noticeDescription">
                    Description
                </label>

                <textarea
                    id="noticeDescription"
                    placeholder="Write the details of the notice..."
                    rows="5"
                    required
                ></textarea>
            </div>

            <div class="notice-form-row">

                <div class="notice-field">
                    <label for="noticeExpiry">
                        Expiry Date
                        <span>Optional</span>
                    </label>

                    <input
                        type="date"
                        id="noticeExpiry"
                    >
                </div>

                <div class="notice-field">
                    <label for="noticeAttachment">
                        Attachment
                        <span>Optional</span>
                    </label>

                    <input
                        type="file"
                        id="noticeAttachment"
                        accept=".pdf,.doc,.docx,.jpg,.jpeg,.png"
                    >
                </div>

            </div>

            <div class="notice-form-actions">

                <button
                    type="button"
                    class="notice-cancel-btn"
                    id="cancelNoticeBtnBottom"
                >
                    Cancel
                </button>

                <button
                    type="submit"
                    class="notice-publish-btn"
                >
                    Publish Notice
                </button>

            </div>

        </form>

    </div>
`;

    document.getElementById("noticeForm").addEventListener("submit", createNotice);
    document
    .getElementById("cancelNoticeBtn")
    .addEventListener("click", () => {
        formContainer.innerHTML = "";
    });

document
    .getElementById("cancelNoticeBtnBottom")
    .addEventListener("click", () => {
        formContainer.innerHTML = "";
    });
}


async function createNotice(event) {

    event.preventDefault();

    const formData = new FormData();

    formData.append(
        "title",
        document.getElementById(
            "noticeTitle"
        ).value.trim()
    );

    formData.append(
        "description",
        document.getElementById(
            "noticeDescription"
        ).value.trim()
    );

    // Notices are automatically for
    // students in the staff member's department
    formData.append(
        "target_audience",
        "Students"
    );

    const expiryDate =
        document.getElementById(
            "noticeExpiry"
        ).value;

    if (expiryDate) {
        formData.append(
            "expiry_date",
            expiryDate
        );
    }

    const attachment =
        document.getElementById(
            "noticeAttachment"
        ).files[0];

    if (attachment) {
        formData.append(
            "attachment",
            attachment
        );
    }

    try {

        const response = await fetch(
            "/api/notices",
            {
                method: "POST",
                credentials: "same-origin",
                body: formData
            }
        );

        const result =
            await response.json();

        if (!response.ok) {
            throw new Error(
                result.error ||
                "Unable to create notice."
            );
        }

        alert("Notice published successfully.");

        document.getElementById(
            "noticeFormContainer"
        ).innerHTML = "";

        loadNotices();

    } catch (error) {

        console.error(
            "Notice creation error:",
            error
        );

        alert(error.message);
    }
}


async function loadNotices() {

    const container =
        document.getElementById(
            "noticesList"
        );

    if (!container) {
        return;
    }

    container.innerHTML =
        "<p>Loading notices...</p>";

    try {

        const response =
            await fetch(
                "/api/notices",
                {
                    credentials: "same-origin"
                }
            );

        const notices =
            await response.json();

        if (!response.ok) {
            throw new Error(
                notices.error ||
                "Unable to load notices."
            );
        }

        if (!notices.length) {

            container.innerHTML = `
                <div class="empty-state">
                    No notices created yet.
                </div>
            `;

            return;
        }

        container.innerHTML =
            notices.map(notice => `

                <div
                    class="card"
                    style="
                        padding:20px;
                        margin-bottom:15px;
                    "
                >

                    <h3>
                        ${escapeHTML(
                            notice.title
                        )}
                    </h3>

                    <p>
                        ${escapeHTML(
                            notice.description
                        )}
                    </p>

                    <div
                        style="
                            margin-top:15px;
                            font-size:13px;
                        "
                    >

                        <p>
                            <strong>Created:</strong>
                            ${escapeHTML(
                                notice.created_at ||
                                ""
                            )}
                        </p>

                        <p>
                            <strong>Expires:</strong>
                            ${escapeHTML(
                                notice.expiry_date ||
                                "No expiry date"
                            )}
                        </p>

                        ${
                            notice.attachment
                                ? `
                                    <p>
                                        <strong>
                                            Attachment:
                                        </strong>
                                        ${escapeHTML(
                                            notice.attachment
                                        )}
                                    </p>
                                `
                                : ""
                        }

                    </div>

                </div>

            `).join("");

    } catch (error) {

        console.error(
            "Notice loading error:",
            error
        );

        container.innerHTML = `
            <div class="empty-state">
                ${escapeHTML(
                    error.message
                )}
            </div>
        `;
    }
}
/* =========================================================
   FACULTY NOTES
   ========================================================= */

function initFacultyNotes() {

    const uploadButton =
        document.getElementById("uploadNoteBtn");

    if (uploadButton) {
        uploadButton.addEventListener(
            "click",
            showNoteUploadForm
        );
    }

    loadFacultyNotes();
}


async function showNoteUploadForm() {

    const formContainer =
        document.getElementById(
            "noteFormContainer"
        );

    if (!formContainer) {
        return;
    }

    formContainer.innerHTML = `
        <div class="notice-form-panel">

            <div class="notice-form-header">

                <div>
                    <span class="section-label">
                        STUDY MATERIAL
                    </span>

                    <h3>Upload Note</h3>

                    <p>
                        Select a subject and upload
                        the study material.
                    </p>
                </div>

                <button
                    type="button"
                    class="notice-close-btn"
                    id="closeNoteFormBtn"
                >
                    ×
                </button>

            </div>

            <form
                id="noteUploadForm"
                class="notice-form"
            >

                <div class="notice-field">

                    <label for="noteSubject">
                        Subject
                    </label>

                    <select
                        id="noteSubject"
                        required
                    >
                        <option value="">
                            Loading subjects...
                        </option>
                    </select>

                </div>

                <div class="notice-field">

                    <label for="noteTitle">
                        Note Title
                    </label>

                    <input
                        type="text"
                        id="noteTitle"
                        placeholder="Enter a title for this material"
                        required
                    >

                </div>

                <div class="notice-field">

                    <label for="noteDescription">
                        Description
                        <span>Optional</span>
                    </label>

                    <textarea
                        id="noteDescription"
                        rows="4"
                        placeholder="Briefly describe this study material..."
                    ></textarea>

                </div>

                <div class="notice-field">

                    <label for="noteFile">
                        Upload File
                    </label>

                    <input
                        type="file"
                        id="noteFile"
                        accept=".pdf,.doc,.docx,.ppt,.pptx"
                        required
                    >

                </div>

                <div class="notice-form-actions">

                    <button
                        type="button"
                        class="notice-cancel-btn"
                        id="cancelNoteBtn"
                    >
                        Cancel
                    </button>

                    <button
                        type="submit"
                        class="notice-publish-btn"
                    >
                        Upload Note
                    </button>

                </div>

            </form>

        </div>
    `;

    document
        .getElementById("closeNoteFormBtn")
        .addEventListener("click", closeNoteForm);

    document
        .getElementById("cancelNoteBtn")
        .addEventListener("click", closeNoteForm);

    document
        .getElementById("noteUploadForm")
        .addEventListener(
            "submit",
            uploadFacultyNote
        );

    await loadFacultyNoteSubjects();
}


function closeNoteForm() {

    const formContainer =
        document.getElementById(
            "noteFormContainer"
        );

    if (formContainer) {
        formContainer.innerHTML = "";
    }
}


async function loadFacultyNoteSubjects() {

    const select =
        document.getElementById("noteSubject");

    if (!select) {
        return;
    }

    try {

        const response =
            await fetch(
                "/api/faculty/subjects"
            );

        const subjects =
            await response.json();

        if (!response.ok) {
            throw new Error(
                subjects.error ||
                "Unable to load subjects."
            );
        }

        select.innerHTML = `
            <option value="">
                Select a subject
            </option>
        `;

        subjects.forEach(subject => {

            const option =
                document.createElement("option");

            option.value =
                subject.subject_id;

            option.textContent =
                `${subject.subject_name} (${subject.subject_code})`;

            select.appendChild(option);
        });

    } catch (error) {

        console.error(
            "Subject loading error:",
            error
        );

        select.innerHTML = `
            <option value="">
                Unable to load subjects
            </option>
        `;
    }
}


async function uploadFacultyNote(event) {

    event.preventDefault();

    const submitButton =
        event.target.querySelector(
            'button[type="submit"]'
        );

    const formData = new FormData();

    formData.append(
        "subject_id",
        document.getElementById(
            "noteSubject"
        ).value
    );

    formData.append(
        "title",
        document.getElementById(
            "noteTitle"
        ).value.trim()
    );

    formData.append(
        "description",
        document.getElementById(
            "noteDescription"
        ).value.trim()
    );

    formData.append(
        "file",
        document.getElementById(
            "noteFile"
        ).files[0]
    );

    try {

        submitButton.disabled = true;
        submitButton.textContent =
            "Uploading...";

        const response =
            await fetch(
                "/api/faculty/notes",
                {
                    method: "POST",
                    body: formData
                }
            );

        const result =
            await response.json();

        if (!response.ok) {
            throw new Error(
                result.error ||
                "Unable to upload note."
            );
        }

        closeNoteForm();

        await loadFacultyNotes();

        alert(
            "Note uploaded successfully."
        );

    } catch (error) {

        console.error(
            "Note upload error:",
            error
        );

        alert(error.message);

    } finally {

        if (submitButton) {
            submitButton.disabled = false;
            submitButton.textContent =
                "Upload Note";
        }
    }
}


async function loadFacultyNotes() {

    const container =
        document.getElementById(
            "facultyNotesList"
        );

    if (!container) {
        return;
    }

    try {

        /*
         * We will add a faculty-specific
         * GET endpoint next.
         */
        const response = await fetch(
    "/api/faculty/notes"
);

        const notes =
            await response.json();

        if (!response.ok) {
            throw new Error(
                notes.error ||
                "Unable to load notes."
            );
        }

        if (notes.length === 0) {

            container.innerHTML = `
                <div class="empty-state">
                    No notes uploaded yet.
                </div>
            `;

            return;
        }

        container.innerHTML =
            notes.map(note => `

                <div
                    class="card item-card"
                    style="margin-bottom:14px;"
                >

                    <h4>
                        ${escapeHTML(
                            note.title
                        )}
                    </h4>

                    <div class="meta">
                        ${escapeHTML(
                            note.subject_name
                        )}
                        (${escapeHTML(
                            note.subject_code
                        )})
                    </div>

                    ${
                        note.description
                            ? `
                                <p style="
                                    color:var(--muted);
                                    font-size:13px;
                                    margin-top:10px;
                                ">
                                    ${escapeHTML(
                                        note.description
                                    )}
                                </p>
                            `
                            : ""
                    }

                    <div style="
                        margin-top:12px;
                        font-size:12px;
                        color:var(--muted);
                    ">
                        Uploaded:
                        ${escapeHTML(
                            note.uploaded_at
                        )}
                    </div>

                </div>

            `).join("");

    } catch (error) {

        console.error(
            "Notes loading error:",
            error
        );

        container.innerHTML = `
            <div class="empty-state">
                ${escapeHTML(
                    error.message
                )}
            </div>
        `;
    }
}
/* =========================================================
   FACULTY STUDENT VOICE
   ========================================================= */

function initFacultyStudentVoice() {
    loadFacultyStudentVoice();
}


async function loadFacultyStudentVoice() {

    const container = document.getElementById(
        "facultyStudentVoiceList"
    );

    if (!container) {
        return;
    }

    container.innerHTML = `
        <div class="notice-loading">
            Loading student submissions...
        </div>
    `;

    try {

        const response = await fetch(
            "/api/faculty/student-voice"
        );

        const voices = await response.json();

        if (!response.ok) {
            throw new Error(
                voices.error ||
                "Unable to load student submissions."
            );
        }

        if (!voices.length) {

            container.innerHTML = `
                <div class="empty-state">
                    No student submissions to review.
                </div>
            `;

            return;
        }

        container.innerHTML = voices.map(voice => {

            const typeClass =
                voice.voice_type === "Complaint"
                    ? "voice-complaint"
                    : "voice-feedback";

            const statusClass =
                voice.status
                    .toLowerCase()
                    .replace(/\s+/g, "-");

            return `
    <div class="voice-card">

        <div class="voice-card-top">

            <div class="voice-main-info">

                <div class="voice-badges">

                    <span class="voice-type ${typeClass}">
                        ${escapeHTML(voice.voice_type)}
                    </span>

                    <span class="voice-status status-${statusClass}">
                        ${escapeHTML(voice.status)}
                    </span>

                </div>

                <h4 class="voice-title">
                    ${escapeHTML(voice.title)}
                </h4>

            </div>

            <div class="voice-date">
                ${escapeHTML(voice.created_at)}
            </div>

        </div>


        <div class="voice-meta">

            <span class="voice-category">
                ${escapeHTML(voice.category)}
            </span>

            <span class="voice-dot">•</span>

            <span>
                ${escapeHTML(voice.target_audience)}
            </span>

        </div>


        <div class="voice-message">
            ${escapeHTML(voice.description)}
        </div>


        <div class="voice-card-footer">

            <div class="voice-student">

                <span class="voice-student-label">
                    Submitted by
                </span>

                <strong>
                    ${escapeHTML(voice.student_name)}
                </strong>

                ${
                    voice.register_no
                        ? `
                            <span class="voice-register">
                                ${escapeHTML(voice.register_no)}
                            </span>
                        `
                        : ""
                }

            </div>


            <div class="voice-status-control">

                <label for="voice-status-${voice.voice_id}">
                    Status
                </label>

                <select
                    id="voice-status-${voice.voice_id}"
                    class="voice-status-select"
                    data-voice-id="${voice.voice_id}"
                >
                    <option
                        value="Pending"
                        ${voice.status === "Pending" ? "selected" : ""}
                    >
                        Pending
                    </option>

                    <option
                        value="In Progress"
                        ${voice.status === "In Progress" ? "selected" : ""}
                    >
                        In Progress
                    </option>

                    <option
                        value="Resolved"
                        ${voice.status === "Resolved" ? "selected" : ""}
                    >
                        Resolved
                    </option>

                </select>

            </div>

        </div>

    </div>
`;
        }).join("");
        container.querySelectorAll(
    ".voice-status-select"
).forEach(select => {

    select.addEventListener(
        "change",
        updateFacultyVoiceStatus
    );

});

    } catch (error) {

        console.error(
            "Student Voice loading error:",
            error
        );

        container.innerHTML = `
            <div class="empty-state">
                ${escapeHTML(error.message)}
            </div>
        `;
    }
}
async function updateFacultyVoiceStatus(event) {

    const select = event.target;

    const voiceId =
        select.dataset.voiceId;

    const status =
        select.value;

    select.disabled = true;

    try {

        const response = await fetch(
            `/api/faculty/student-voice/${voiceId}/status`,
            {
                method: "PUT",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    status: status
                })
            }
        );

        const result =
            await response.json();

        if (!response.ok) {
            throw new Error(
                result.error ||
                "Unable to update status."
            );
        }

        await loadFacultyStudentVoice();

    } catch (error) {

        console.error(
            "Status update error:",
            error
        );

        alert(error.message);

        // Reload to restore the original status
        await loadFacultyStudentVoice();

    }
}
