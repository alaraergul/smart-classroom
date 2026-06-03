import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import api from "../api";

function ScanAttendance() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const token = searchParams.get("token");

  const [status, setStatus] = useState("Preparing attendance submission...");
  const [error, setError] = useState("");
  const [distance, setDistance] = useState(null);

  async function submitWithLocation() {
    setError("");
    setDistance(null);

    if (!token) {
      setError("Attendance token was not found.");
      return;
    }

    if (!navigator.geolocation) {
      setError("This device does not support location services.");
      return;
    }

    setStatus("Waiting for location permission...");

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          setStatus("Submitting attendance...");

          const response = await api.post("/attendance/mark", {
            token: token,
            lat: position.coords.latitude,
            lon: position.coords.longitude,
            accuracy_m: position.coords.accuracy,
          });

          setDistance(response.data.distance_m);

          if (response.data.message === "Already submitted") {
            setStatus(`Attendance was already submitted before. Status: ${response.data.status}.`);
          } else if (response.data.status === "present") {
            setStatus("Attendance successfully recorded.");
          } else if (response.data.status === "rejected") {
            setError("Attendance rejected. You are outside the allowed area.");
          } else {
            setStatus(`Attendance result: ${response.data.status}`);
          }

        } catch (err) {
          setError("Attendance could not be submitted. QR may be expired or session may be closed.");
        }
      },
      () => {
        setError("Location permission is required for attendance.");
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      }
    );
  }

  useEffect(() => {
    submitWithLocation();
  }, []);

  return (
    <div className="scan-page">
      <div className="scan-card">
        <div className="scan-icon">📍</div>

        <h1>Attendance Check</h1>

        {error ? (
          <>
            <div className="scan-error-box">{error}</div>

            {distance !== null && (
              <p className="muted">Distance: {distance} m</p>
            )}

            <button onClick={submitWithLocation}>Try Again</button>
          </>
        ) : (
          <>
            <div className="scan-success-box">{status}</div>

            {distance !== null && (
              <p className="muted">Distance: {distance} m</p>
            )}
          </>
        )}

        <button
          className="secondary"
          onClick={() => navigate("/dashboard")}
        >
          Back to Dashboard
        </button>
      </div>
    </div>
  );
}

export default ScanAttendance;