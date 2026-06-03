import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api";

function Dashboard() {
  const navigate = useNavigate();

  const role = localStorage.getItem("role");
  const fullName = localStorage.getItem("full_name");

  const [activeMenu, setActiveMenu] = useState("courses");
  const [courses, setCourses] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [studentRiskReports, setStudentRiskReports] = useState([]);
  const [settingsData, setSettingsData] = useState(null);
  const [passwordForm, setPasswordForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [passwordLoading, setPasswordLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  async function loadCourses() {
    try {
      const endpoint = role === "teacher" ? "/teacher/courses" : "/student/courses";
      const response = await api.get(endpoint);
      setCourses(response.data);

      if (role === "student") {
        await loadStudentRiskReports(response.data);
      }
    } catch (err) {
      setError("Courses could not be loaded.");
    }
  }

  async function loadAppointments() {
    setError("");

    try {
      const endpoint = role === "teacher" ? "/teacher/appointments" : "/student/appointments";
      const response = await api.get(endpoint);
      setAppointments(response.data);
    } catch (err) {
      setError("Appointments could not be loaded.");
    }
  }

  async function loadStudentRiskReports(courseList) {
    try {
      const reports = await Promise.all(
        courseList.map(async (course) => {
          const response = await api.get(
            `/student/course/${course.course_id}/academic-report`
          );

          return response.data;
        })
      );

      setStudentRiskReports(reports);
    } catch (err) {
      console.log("Academic risk reports could not be loaded.", err);
    }
  }

  async function loadSettings() {
    setError("");

    try {
      const response = await api.get("/settings/overview");
      setSettingsData(response.data);
    } catch (err) {
      setError("Settings could not be loaded.");
    }
  }

  async function changePassword(e) {
    e.preventDefault();
    setError("");
    setMessage("");

    if (passwordForm.new_password !== passwordForm.confirm_password) {
      setError("New password and confirmation do not match.");
      return;
    }

    if (passwordForm.new_password.length < 6) {
      setError("New password must be at least 6 characters.");
      return;
    }

    setPasswordLoading(true);

    try {
      await api.post("/settings/change-password", {
        current_password: passwordForm.current_password,
        new_password: passwordForm.new_password,
      });

      setPasswordForm({
        current_password: "",
        new_password: "",
        confirm_password: "",
      });

      setMessage("Password changed successfully.");
    } catch (err) {
      setError(err.response?.data?.detail || "Password could not be changed.");
    } finally {
      setPasswordLoading(false);
    }
  }

  async function cancelAppointment(appointmentId) {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this appointment?"
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {
      await api.post(`/appointments/${appointmentId}/cancel`, {
        cancel_note: "Appointment cancelled by user.",
      });

      setMessage("Appointment cancelled successfully.");
      loadAppointments();
    } catch (err) {
      setError("Appointment could not be cancelled.");
    }
  }

  async function decideAppointment(appointmentId, action) {
    setError("");
    setMessage("");

    try {
      await api.post(`/appointments/${appointmentId}/decision`, {
        action: action,
        teacher_response_note:
          action === "approve"
            ? "Your appointment request has been approved."
            : "Your appointment request has been rejected.",
      });

      setMessage(`Appointment ${action}d successfully.`);
      loadAppointments();
    } catch (err) {
      setError("Appointment decision could not be saved.");
    }
  }

  async function logout() {
    try {
      await api.post("/logout");
    } catch (err) {
      console.log("Logout request failed, clearing local session.");
    }

    localStorage.clear();
    navigate("/");
  }

  function changeMenu(menuName) {
    setActiveMenu(menuName);
    setMobileMenuOpen(false);
    setError("");
    setMessage("");

    if (menuName === "officeHours") {
      loadAppointments();
    }

    if (menuName === "settings") {
      loadSettings();
    }
  }

  function getRiskClass(value) {
    if (value === "HIGH_RISK") return "risk-high";
    if (value === "RISK") return "risk-medium";
    if (value === "SAFE") return "risk-safe";
    if (value === "PENDING") return "risk-pending";

    if (value === "COURSE_HIGH_RISK") return "risk-high";
    if (value === "COURSE_ATTENDANCE_RISK") return "risk-medium";
    if (value === "COURSE_GRADE_RISK") return "risk-medium";
    if (value === "COURSE_MONITORING") return "risk-pending";
    if (value === "COURSE_SAFE") return "risk-safe";

    return "";
  }

  function getAppointmentDisplayStatus(appointment) {
    const status = appointment.status;
    const endTime = new Date(
      appointment.appointment_end || appointment.appointment_start
    ).getTime();

    if (Number.isNaN(endTime)) {
      return status;
    }

    const isPast = endTime < Date.now();

    if (status === "approved" && isPast) {
      return "completed";
    }

    if (status === "pending" && isPast) {
      return "expired";
    }

    return status;
  }

  function canCancelAppointment(appointment) {
    const displayStatus = getAppointmentDisplayStatus(appointment);

    return ["pending", "approved"].includes(displayStatus);
  }

  useEffect(() => {
    loadCourses();
    loadSettings();
  }, []);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="small-logo">SC</div>
          <span>Smart Classroom</span>
        </div>

        <nav>
          <button
            className={`nav-item ${activeMenu === "courses" ? "active" : ""}`}
            onClick={() => changeMenu("courses")}
          >
            Courses
          </button>

          <button
            className={`nav-item ${activeMenu === "officeHours" ? "active" : ""}`}
            onClick={() => changeMenu("officeHours")}
          >
            Office Hours
          </button>

          {role === "student" && (
            <button
              className={`nav-item ${activeMenu === "academicRisk" ? "active" : ""}`}
              onClick={() => changeMenu("academicRisk")}
            >
              Academic Risk
            </button>
          )}

          <button
            className={`nav-item ${activeMenu === "settings" ? "active" : ""}`}
            onClick={() => changeMenu("settings")}
          >
            Settings
          </button>
        </nav>

        <button className="logout-button" onClick={logout}>
          Logout
        </button>
      </aside>

      <main className="main-area">
        <header className="page-header">
          <div>
            <p className="eyebrow">
              {role === "teacher" ? "Teacher Portal" : "Student Portal"}
            </p>

            <h1>Welcome, {fullName}</h1>

            <p className="muted">
              Manage your courses, office hours, appointments, attendance, and reports.
            </p>
          </div>
        </header>

        {error && <p className="error">{error}</p>}
        {message && <p className="success">{message}</p>}

        {settingsData?.summary?.pending_appointments > 0 && (
          <div className="dashboard-alert">
            <div>
              <strong>
                {role === "teacher"
                  ? "You have pending appointment requests."
                  : "You have pending appointment updates."}
              </strong>
              <p>
                {settingsData.summary.pending_appointments} appointment
                {settingsData.summary.pending_appointments > 1 ? "s" : ""} waiting.
              </p>
            </div>

            <button
              type="button"
              className="secondary"
              onClick={() => changeMenu("officeHours")}
            >
              View
            </button>
          </div>
        )}

        {activeMenu === "courses" && (
          <section className="course-grid">
            {courses.map((course, index) => (
              <div
                className="classroom-card"
                key={course.course_id}
                onClick={() => navigate(`/course/${course.course_id}`)}
              >
                <div className={`course-banner banner-${index % 5}`}>
                  <h2>{course.title}</h2>

                  <p>
                    {role === "teacher"
                      ? "Teacher course"
                      : `Section: ${course.section_name || "-"}`}
                  </p>
                </div>

                <div className="course-card-body">
                  <p className="muted">Course ID: {course.course_id}</p>

                  {role === "student" && (
                    <p>
                      Required Attendance:{" "}
                      <strong>{course.required_attendance_percent}%</strong>
                    </p>
                  )}

                  <button
                    type="button"
                    className="open-course-button"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/course/${course.course_id}`);
                    }}
                  >
                    Open Course
                  </button>
                </div>
              </div>
            ))}
          </section>
        )}

        {activeMenu === "officeHours" && (
          <section className="panel">
            <h2>Office Hours</h2>

            {role === "student" && (
              <p className="muted">
                Here you can see your appointment requests. To request a new appointment,
                open a course and use the Office Hours tab.
              </p>
            )}

            {role === "teacher" && (
              <p className="muted">
                Here you can see appointment requests sent by students.
              </p>
            )}

            {appointments.length === 0 && (
              <div className="empty-state">
                No appointment request found.
              </div>
            )}

            <div className="appointment-list">
              {appointments.map((appointment) => (
                <div
                  className="appointment-card"
                  key={appointment.appointment_id}
                >
                  <div>
                    <h3>
                      {role === "teacher"
                        ? appointment.student_name || "Student"
                        : appointment.teacher_name || "Teacher"}
                    </h3>

                    <p>{appointment.purpose}</p>

                    <p className="muted">
                      {new Date(appointment.appointment_start).toLocaleString()} -{" "}
                      {new Date(appointment.appointment_end).toLocaleTimeString()}
                    </p>

                    <p>
                      Status:{" "}
                      <strong className={`status-text ${getAppointmentDisplayStatus(appointment)}`}>
                        {getAppointmentDisplayStatus(appointment)}
                      </strong>
                    </p>

                    {appointment.teacher_response_note && (
                      <p className="muted">{appointment.teacher_response_note}</p>
                    )}
                  </div>

                  <div className="button-row">
                    {role === "teacher" &&
                      getAppointmentDisplayStatus(appointment) === "pending" && (
                        <>
                          <button
                            type="button"
                            onClick={() =>
                              decideAppointment(
                                appointment.appointment_id,
                                "approve"
                              )
                            }
                          >
                            Approve
                          </button>

                          <button
                            type="button"
                            className="secondary"
                            onClick={() =>
                              decideAppointment(
                                appointment.appointment_id,
                                "reject"
                              )
                            }
                          >
                            Reject
                          </button>
                        </>
                      )}

                    {canCancelAppointment(appointment) && (
                      <button
                        type="button"
                        className="danger-button"
                        onClick={() =>
                          cancelAppointment(appointment.appointment_id)
                        }
                      >
                        Cancel
                      </button>
                    )}

                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {activeMenu === "academicRisk" && role === "student" && (
          <section className="panel">
            <h2>Academic Risk</h2>
            <p className="muted">
              You can see your risk status for each course. Click Detail to see
              attendance, grade, trend, and recommendation.
            </p>

            {studentRiskReports.length === 0 && (
              <div className="empty-state">
                Academic risk report could not be loaded yet.
              </div>
            )}

            <div className="risk-course-list">
              {studentRiskReports.map((report) => (
                <div className="risk-course-card" key={report.course_id}>
                  <div>
                    <h3>{report.course_title}</h3>

                    <p className="muted">
                      Section: {report.section_name || "-"}
                    </p>

                    <div className="stats-grid">
                      <div className="stat-card">
                        <span>Attendance</span>
                        <strong>
                          {
                            report.selected_course_metrics.attendance
                              .attendance_percent
                          }
                          %
                        </strong>
                      </div>

                      <div className="stat-card">
                        <span>Present</span>
                        <strong>
                          {
                            report.selected_course_metrics.attendance
                              .present_sessions
                          }
                          /
                          {
                            report.selected_course_metrics.attendance
                              .total_sessions
                          }
                        </strong>
                      </div>

                      <div className="stat-card">
                        <span>Average Grade</span>
                        <strong>
                          {report.selected_course_metrics.avg_assignment_grade ??
                            "-"}
                        </strong>
                      </div>

                      <div className="stat-card">
                        <span>Course Status</span>
                        <strong>
                          <span className={`badge ${getRiskClass(report.course_risk_status)}`}>
                            {report.course_risk_label || "Unknown"}
                          </span>
                        </strong>
                      </div>

                      <div className="stat-card">
                        <span>Overall Risk</span>
                        <strong>
                          <span
                            className={`badge ${getRiskClass(report.overall_model_prediction)}`}
                          >
                            {report.overall_model_prediction || "Unknown"}
                          </span>
                        </strong>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/student/course/${report.course_id}/report`)
                      }
                    >
                      Detail
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {activeMenu === "settings" && (
          <section className="settings-layout">
            <div className="panel profile-panel">
              <div className="settings-profile-header">
                <div className="settings-avatar">
                  {settingsData?.profile?.full_name
                    ? settingsData.profile.full_name.charAt(0).toUpperCase()
                    : fullName?.charAt(0).toUpperCase() || "U"}
                </div>

                <div>
                  <p className="eyebrow">Profile</p>
                  <h2>{settingsData?.profile?.full_name || fullName}</h2>
                  <p className="muted">{settingsData?.profile?.email}</p>
                  <span className="role-pill">
                    {role === "teacher" ? "Teacher" : "Student"}
                  </span>
                </div>
              </div>

              <div className="settings-summary-grid">
                <div className="stat-card">
                  <span>Courses</span>
                  <strong>{settingsData?.summary?.courses_count ?? 0}</strong>
                </div>

                <div className="stat-card">
                  <span>Appointments</span>
                  <strong>{settingsData?.summary?.pending_appointments ?? 0}</strong>
                </div>

                {role === "student" && (
                  <>
                    <div className="stat-card">
                      <span>Submitted</span>
                      <strong>{settingsData?.summary?.submitted_assignments ?? 0}</strong>
                    </div>

                    <div className="stat-card">
                      <span>Graded</span>
                      <strong>{settingsData?.summary?.graded_assignments ?? 0}</strong>
                    </div>
                  </>
                )}

                {role === "teacher" && (
                  <div className="stat-card">
                    <span>Ungraded</span>
                    <strong>{settingsData?.summary?.ungraded_submissions ?? 0}</strong>
                  </div>
                )}
              </div>
            </div>

            <div className="panel">
              <h2>Notifications</h2>
              <p className="muted">
                Recent activity from assignments, grades, and appointments.
              </p>

              {!settingsData?.notifications?.length && (
                <div className="empty-state">No notifications yet.</div>
              )}

              <div className="notification-list">
                {settingsData?.notifications?.map((item, index) => (
                  <div className="notification-card" key={`${item.type}-${index}`}>
                    <div className={`notification-icon ${item.type}`}>
                      {item.type === "grade"
                        ? "✓"
                        : item.type === "appointment"
                          ? "🕒"
                          : item.type === "submission"
                            ? "📄"
                            : "!"}
                    </div>

                    <div>
                      <h3>{item.title}</h3>
                      <p>{item.message}</p>

                      {item.course_title && (
                        <p className="muted">Course: {item.course_title}</p>
                      )}

                      {item.appointment_start && (
                        <p className="muted">
                          Time: {new Date(item.appointment_start).toLocaleString()}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {role === "student" && (
              <div className="panel">
                <h2>My Work</h2>
                <p className="muted">
                  Your assignment submission and grade status, similar to Google Classroom.
                </p>

                {!settingsData?.my_work?.length && (
                  <div className="empty-state">No assignments found yet.</div>
                )}

                <div className="my-work-list">
                  {settingsData?.my_work?.map((work) => (
                    <div className="my-work-row" key={work.assignment_id}>
                      <div>
                        <h3>{work.assignment_title}</h3>
                        <p className="muted">{work.course_title}</p>

                        <p>
                          Status:{" "}
                          <strong className={work.submitted ? "text-success" : "text-warning"}>
                            {work.submitted ? "Submitted" : "Not submitted"}
                          </strong>
                        </p>

                        <p>
                          Grade:{" "}
                          <strong>
                            {work.grade ?? "Not graded yet"} / {work.max_points}
                          </strong>
                        </p>

                        {work.due_date && (
                          <p className="muted">
                            Due: {new Date(work.due_date).toLocaleString()}
                          </p>
                        )}
                      </div>

                      <button
                        type="button"
                        className="secondary"
                        onClick={() => navigate(`/course/${work.course_id}`)}
                      >
                        Open Course
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="panel">
              <h2>Change Password</h2>
              <p className="muted">
                Enter your current password and choose a new password.
              </p>

              <form onSubmit={changePassword} className="password-form">
                <label>Current Password</label>
                <input
                  type="password"
                  value={passwordForm.current_password}
                  onChange={(e) =>
                    setPasswordForm({
                      ...passwordForm,
                      current_password: e.target.value,
                    })
                  }
                  placeholder="Current password"
                />

                <label>New Password</label>
                <input
                  type="password"
                  value={passwordForm.new_password}
                  onChange={(e) =>
                    setPasswordForm({
                      ...passwordForm,
                      new_password: e.target.value,
                    })
                  }
                  placeholder="New password"
                />

                <label>Confirm New Password</label>
                <input
                  type="password"
                  value={passwordForm.confirm_password}
                  onChange={(e) =>
                    setPasswordForm({
                      ...passwordForm,
                      confirm_password: e.target.value,
                    })
                  }
                  placeholder="Confirm new password"
                />

                <button type="submit" disabled={passwordLoading}>
                  {passwordLoading ? "Saving..." : "Change Password"}
                </button>
              </form>
            </div>
          </section>
        )}

      </main>

      <nav className="mobile-bottom-nav">
        <button
          type="button"
          className={`mobile-bottom-item ${activeMenu === "courses" ? "active" : ""
            }`}
          onClick={() => changeMenu("courses")}
        >
          <span>⌂</span>
          <small>Courses</small>
        </button>

        <button
          type="button"
          className="mobile-bottom-item"
          onClick={() => setMobileMenuOpen(true)}
        >
          <span>☰</span>
          <small>Menu</small>
        </button>

        <button
          type="button"
          className="mobile-bottom-item logout-mobile-shortcut"
          onClick={logout}
        >
          <span>⎋</span>
          <small>Logout</small>
        </button>
      </nav>

      {mobileMenuOpen && (
        <div
          className="mobile-menu-backdrop"
          onClick={() => setMobileMenuOpen(false)}
        >
          <div
            className="mobile-menu-sheet"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mobile-sheet-handle"></div>

            <div className="mobile-sheet-header">
              <div>
                <p className="eyebrow">Menu</p>
                <h3>Smart Classroom</h3>
              </div>

              <button
                type="button"
                className="mobile-sheet-close"
                onClick={() => setMobileMenuOpen(false)}
              >
                ×
              </button>
            </div>

            <div className="mobile-profile-card">
              <div className="mobile-profile-avatar">
                {fullName ? fullName.charAt(0).toUpperCase() : "U"}
              </div>

              <div>
                <strong>{fullName || "User"}</strong>
                <p>{role === "teacher" ? "Teacher Portal" : "Student Portal"}</p>
              </div>
            </div>

            <div className="mobile-sheet-actions">
              <button
                type="button"
                className={`mobile-sheet-action ${activeMenu === "courses" ? "active" : ""
                  }`}
                onClick={() => changeMenu("courses")}
              >
                <span>📚</span>
                Courses
              </button>

              <button
                type="button"
                className={`mobile-sheet-action ${activeMenu === "officeHours" ? "active" : ""
                  }`}
                onClick={() => changeMenu("officeHours")}
              >
                <span>🕒</span>
                Office Hours
              </button>

              {role === "student" && (
                <button
                  type="button"
                  className={`mobile-sheet-action ${activeMenu === "academicRisk" ? "active" : ""
                    }`}
                  onClick={() => changeMenu("academicRisk")}
                >
                  <span>📊</span>
                  Academic Risk
                </button>
              )}

              <button
                type="button"
                className={`mobile-sheet-action ${activeMenu === "settings" ? "active" : ""
                  }`}
                onClick={() => changeMenu("settings")}
              >
                <span>⚙️</span>
                Settings
              </button>
            </div>

            <button
              type="button"
              className="mobile-sheet-logout"
              onClick={logout}
            >
              Logout
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default Dashboard;