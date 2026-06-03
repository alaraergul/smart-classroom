import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api";

function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleLogin(e) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const response = await api.post("/login", {
        email,
        password,
      });

      const data = response.data;

      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("role", data.user.role);
      localStorage.setItem("user_id", data.user.id);
      localStorage.setItem("full_name", data.user.full_name);
      localStorage.setItem("email", data.user.email);

      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError("Login failed. Please check your email and password.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <div className="login-left">
        <div className="brand-box">
          <div className="brand-icon">SC</div>
          <h1>Smart Classroom</h1>
          <p>
            A modern classroom management system for attendance,
            assignments, materials, office hours, and academic risk tracking.
          </p>
        </div>
      </div>

      <div className="login-right">
        <div className="login-card">
          <h2>Sign in</h2>
          <p className="muted">Use your university account to continue.</p>

          <form onSubmit={handleLogin}>
            <label>Email</label>
            <input
              type="email"
              placeholder="example@uni.edu"
              value={email}
              autoComplete="off"
              onChange={(e) => setEmail(e.target.value)}
            />

            <label>Password</label>
            <input
              type="password"
              placeholder="Enter your password"
              value={password}
              autoComplete="new-password"
              onChange={(e) => setPassword(e.target.value)}
            />

            {error && <p className="error">{error}</p>}

            <button type="submit" disabled={loading}>
              {loading ? "Signing in..." : "Login"}
            </button>
          </form>

          <div className="demo-hint">
            <p>
              <strong>Example teacher:</strong><br />
              teachername@uni.edu
            </p>

            <p>
              <strong>Example student:</strong><br />
              studentname@uni.edu
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Login;