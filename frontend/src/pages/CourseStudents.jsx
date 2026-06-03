import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api";

function CourseStudents() {
  const { courseId } = useParams();

  const [students, setStudents] = useState([]);
  const [error, setError] = useState("");

  async function loadStudents() {
    try {
      const response = await api.get(`/courses/${courseId}/students`);
      setStudents(response.data);
    } catch (err) {
      setError("Could not load students.");
    }
  }

  useEffect(() => {
    loadStudents();
  }, [courseId]);

  return (
    <div className="page">
      <h1>Course Students</h1>
      <p className="muted">Course ID: {courseId}</p>

      {error && <p className="error">{error}</p>}

      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Student</th>
              <th>Email</th>
              <th>Section</th>
              <th>Academic Report</th>
            </tr>
          </thead>

          <tbody>
            {students.map((student) => (
              <tr key={student.id}>
                <td>{student.full_name}</td>
                <td>{student.email}</td>
                <td>{student.section_name || "-"}</td>
                <td>
                  <Link to={`/course/${courseId}`}>
                    Open Course People Tab
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Link className="back-link" to="/teacher">Back to dashboard</Link>
    </div>
  );
}

export default CourseStudents;