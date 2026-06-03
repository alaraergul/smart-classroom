import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api";

function StudentAcademicReport() {
  const { courseId } = useParams();

  const [report, setReport] = useState(null);
  const [submissions, setSubmissions] = useState([]);
  const [error, setError] = useState("");

  async function loadReport() {
    try {
      const reportResponse = await api.get(
        `/student/course/${courseId}/academic-report`
      );

      const submissionsResponse = await api.get(
        `/student/course/${courseId}/my-submissions`
      );

      setReport(reportResponse.data);
      setSubmissions(submissionsResponse.data);
    } catch (err) {
      setError("Could not load academic report.");
    }
  }

  useEffect(() => {
    loadReport();
  }, [courseId]);

  if (!report) {
    return (
      <div className="page">
        <p>Loading...</p>
        {error && <p className="error">{error}</p>}
      </div>
    );
  }

  const attendance = report.selected_course_metrics.attendance;
  const selectedMetrics = report.selected_course_metrics;
  const otherMetrics = report.other_courses_metrics;
  const overallMetrics = report.overall_metrics;

  return (
    <div className="page">
      <div className="topbar">
        <div>
          <h1>Academic Risk Detail</h1>
          <p className="muted">{report.course_title}</p>
        </div>

        <Link className="back-link" to="/dashboard">
          Back to Dashboard
        </Link>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="grid">
        <div className="card">
          <h3>Attendance</h3>
          <p className="big-number">{attendance.attendance_percent}%</p>
          <p>
            Present: {attendance.present_sessions} / {attendance.total_sessions}
          </p>
          <p>
            Required:{" "}
            <strong>{selectedMetrics.required_attendance_percent}%</strong>
          </p>
        </div>

        <div className="card">
          <h3>Average Grade</h3>
          <p className="big-number">
            {selectedMetrics.avg_assignment_grade ?? "-"}
          </p>
          <p className="muted">Course assignment average</p>
        </div>

        <div className="card">
          <h3>Course Status</h3>
          <p>
            <span className={`risk-pill ${report.course_risk_status}`}>
              {report.course_risk_label || "Unknown"}
            </span>
          </p>
          <p>{report.course_risk_reason}</p>
          <p>
            <strong>{report.course_academic_status || "-"}</strong>
          </p>
          <p className="muted">{report.course_recommendation || "-"}</p>
        </div>

        <div className="card">
          <h3>Overall Student Risk</h3>
          <p>
            <span className={`risk-pill ${report.overall_model_prediction}`}>
              {report.overall_model_prediction || "Unknown"}
            </span>
          </p>
          <p>
            <strong>{report.overall_academic_status || "-"}</strong>
          </p>
          <p className="muted">
            {report.overall_recommendation ||
              "This uses attendance, grades, other courses, and failed/problem courses."}
          </p>
        </div>
        <div className="card">
          <h3>Trends</h3>
          <p>
            Attendance Trend:{" "}
            <strong>{selectedMetrics.recent_attendance_trend}</strong>
          </p>
          <p>
            Grade Trend: <strong>{selectedMetrics.recent_grade_trend}</strong>
          </p>
        </div>
      </div>

      <div className="card">
        <h3>Course Attendance Detail</h3>

        <table>
          <thead>
            <tr>
              <th>Total Sessions</th>
              <th>Present</th>
              <th>Absent / Not Present</th>
              <th>Attendance %</th>
              <th>Required %</th>
            </tr>
          </thead>

          <tbody>
            <tr>
              <td>{attendance.total_sessions}</td>
              <td>{attendance.present_sessions}</td>
              <td>{attendance.total_sessions - attendance.present_sessions}</td>
              <td>{attendance.attendance_percent}%</td>
              <td>{selectedMetrics.required_attendance_percent}%</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Assignment and Grade Detail</h3>

        {submissions.length === 0 && (
          <p className="muted">No assignment data found.</p>
        )}

        {submissions.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Assignment</th>
                <th>Submitted</th>
                <th>Grade</th>
                <th>Max Points</th>
                <th>Submitted At</th>
                <th>File</th>
              </tr>
            </thead>

            <tbody>
              {submissions.map((item) => (
                <tr key={item.assignment_id}>
                  <td>{item.title}</td>

                  <td>
                    {item.submitted ? (
                      <strong>Submitted</strong>
                    ) : (
                      <span className="muted">Not submitted</span>
                    )}
                  </td>

                  <td>{item.grade ?? "Not graded yet"}</td>
                  <td>{item.max_points}</td>

                  <td>
                    {item.submitted_at
                      ? new Date(item.submitted_at).toLocaleString()
                      : "-"}
                  </td>

                  <td>
                    {item.submission_file_url ? (
                      <a
                        href={`http://localhost:8000${item.submission_file_url}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open File
                      </a>
                    ) : (
                      "-"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="grid">
        <div className="card">
          <h3>Other Courses</h3>

          <p>
            Other Courses Count:{" "}
            <strong>{otherMetrics.other_courses_count}</strong>
          </p>

          <p>
            Other Courses Avg Attendance:{" "}
            <strong>{otherMetrics.other_courses_avg_attendance}%</strong>
          </p>

          <p>
            Other Courses Avg Grade:{" "}
            <strong>{otherMetrics.other_courses_avg_grade}</strong>
          </p>

          <p>
            Failed / Problem Courses:{" "}
            <strong>{otherMetrics.failed_courses_count}</strong>
          </p>

          <p>
            Courses Below Attendance Threshold:{" "}
            <strong>{otherMetrics.courses_below_attendance_threshold}</strong>
          </p>
        </div>

        <div className="card">
          <h3>Overall Academic Situation</h3>

          <p>
            Total Courses:{" "}
            <strong>{overallMetrics.overall_courses_count}</strong>
          </p>

          <p>
            Overall Avg Attendance:{" "}
            <strong>{overallMetrics.overall_avg_attendance}%</strong>
          </p>

          <p>
            Overall Avg Grade:{" "}
            <strong>{overallMetrics.overall_avg_grade}</strong>
          </p>
        </div>
      </div>

      <div className="card">
        <h3>Interpretation</h3>
        <p>{report.interpretation}</p>

        <h3>Recommendation</h3>
        <p>{report.recommendation}</p>
      </div>
    </div>
  );
}

export default StudentAcademicReport;