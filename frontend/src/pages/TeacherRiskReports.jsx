import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api";

function TeacherRiskReports() {
  const { courseId } = useParams();

  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  async function loadReports() {
    try {
      const response = await api.get(`/teacher/course/${courseId}/academic-risk-reports`);
      setData(response.data);
    } catch (err) {
      setError("Could not load academic risk reports.");
    }
  }

  useEffect(() => {
    loadReports();
  }, [courseId]);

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

  if (!data) {
    return (
      <div className="page">
        <p>Loading...</p>
        {error && <p className="error">{error}</p>}
      </div>
    );
  }

  return (
    <div className="page">
      <h1>Academic Risk Reports</h1>
      <p className="muted">{data.course_title}</p>

      {error && <p className="error">{error}</p>}

      <div className="summary-grid">
        <div className="card">
          <h3>Total Students</h3>
          <p className="big-number">{data.total_students}</p>
        </div>
      </div>

      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Student</th>
              <th>Section</th>
              <th>Attendance</th>
              <th>Average Grade</th>
              <th>Course Status</th>
              <th>Course Academic Status</th>
              <th>Course Recommendation</th>
              <th>Overall Risk</th>
              <th>Overall Academic Status</th>
              <th>Overall Recommendation</th>
            </tr>
          </thead>

          <tbody>
            {data.reports.map((report) => (
              <tr key={report.student_id}>
                <td>{report.student_name}</td>
                <td>{report.section_name || "-"}</td>
                <td>{report.attendance_percent}%</td>
                <td>{report.avg_assignment_grade ?? "-"}</td>
                <td>
                  <span className={`badge ${getRiskClass(report.course_risk_status)}`}>
                    {report.course_risk_label || "Unknown"}
                  </span>
                </td>

                <td>{report.course_academic_status || "-"}</td>
                <td>{report.course_recommendation || "-"}</td>

                <td>
                  <span className={`badge ${getRiskClass(report.overall_model_prediction)}`}>
                    {report.overall_model_prediction || "Unknown"}
                  </span>
                </td>

                <td>{report.overall_academic_status || "-"}</td>
                <td>{report.overall_recommendation || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Link className="back-link" to="/teacher">Back to dashboard</Link>
    </div>
  );
}

export default TeacherRiskReports;