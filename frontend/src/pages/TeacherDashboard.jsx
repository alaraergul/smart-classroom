import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api";

function TeacherDashboard() {
  const navigate = useNavigate();

  const [courses, setCourses] = useState([]);
  const [error, setError] = useState("");

  async function loadCourses() {
    try {
      const response = await api.get("/teacher/courses");
      setCourses(response.data);
    } catch (err) {
      setError("Could not load teacher courses.");
    }
  }

  function logout() {
    localStorage.clear();
    navigate("/");
  }

  useEffect(() => {
    loadCourses();
  }, []);

  return (
    <div className="page">
      <div className="topbar">
        <div>
          <h1>Teacher Dashboard</h1>
          <p className="muted">Welcome, {localStorage.getItem("full_name")}</p>
        </div>
        <button className="secondary" onClick={logout}>Logout</button>
      </div>

      {error && <p className="error">{error}</p>}

      <h2>My Courses</h2>

      <div className="grid">
        {courses.map((course) => (
          <div className="card" key={course.course_id}>
            <h3>{course.title}</h3>
            <p className="muted">Course ID: {course.course_id}</p>

            <div className="actions">
              <Link to={`/teacher/course/${course.course_id}/students`}>
                Students
              </Link>

              <Link to={`/teacher/course/${course.course_id}/risk-reports`}>
                Risk Reports
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default TeacherDashboard;