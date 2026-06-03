import { useEffect, useRef, useState } from "react";
import { QRCodeCanvas } from "qrcode.react";
import { Html5Qrcode } from "html5-qrcode";
import { useNavigate, useParams } from "react-router-dom";
import api from "../api";

function CoursePage() {
  const { courseId } = useParams();
  const navigate = useNavigate();

  const role = localStorage.getItem("role");

  const [activeTab, setActiveTab] = useState("stream");

  const [students, setStudents] = useState([]);
  const [coursePeople, setCoursePeople] = useState(null);
  const [peopleSortBy, setPeopleSortBy] = useState("name_az");
  const [peopleSearch, setPeopleSearch] = useState("");
  const [qrScreenOpen, setQrScreenOpen] = useState(false);
  const [assignments, setAssignments] = useState([]);
  const [announcements, setAnnouncements] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [riskReports, setRiskReports] = useState(null);
  const [studentReport, setStudentReport] = useState(null);

  const [attendanceSession, setAttendanceSession] = useState(null);
  const [attendanceReport, setAttendanceReport] = useState(null);
  const [attendanceSessions, setAttendanceSessions] = useState([]);
  const [showSessionHistory, setShowSessionHistory] = useState(false);
  const [scanResult, setScanResult] = useState(null);
  const [scanError, setScanError] = useState("");
  const [lastAttendanceSessionId, setLastAttendanceSessionId] = useState(
    localStorage.getItem(`last_attendance_session_${courseId}`) || ""
  );
  const [isScanning, setIsScanning] = useState(false);
  const [isSubmittingAttendance, setIsSubmittingAttendance] = useState(false);
  const scannerRef = useRef(null);
  const scanLockRef = useRef(false);
  const [newAnnouncement, setNewAnnouncement] = useState({
    title: "",
    message: "",
  });

  const [announcementComments, setAnnouncementComments] = useState({});
  const [commentInputs, setCommentInputs] = useState({});

  const [selectedAnnouncement, setSelectedAnnouncement] = useState(null);

  const [selectedAssignment, setSelectedAssignment] = useState(null);
  const [submissions, setSubmissions] = useState([]);
  const [submissionContent, setSubmissionContent] = useState("");
  const [grades, setGrades] = useState({});

  const [assignmentFile, setAssignmentFile] = useState(null);
  const [submissionFiles, setSubmissionFiles] = useState({});
  const [mySubmissions, setMySubmissions] = useState([]);
  const [newMaterial, setNewMaterial] = useState({
    title: "",
    material_type: "link",
    url: "",
    description: "",
  });

  const [newAssignment, setNewAssignment] = useState({
    title: "",
    description: "",
    due_date_iso: "",
    max_points: 100,
  });

  const [attendanceToken, setAttendanceToken] = useState("");
  const [studentAttendanceToken, setStudentAttendanceToken] = useState("");
  const [courseTeacherId, setCourseTeacherId] = useState(null);
  const [officeRules, setOfficeRules] = useState([]);
  const [appointmentSlots, setAppointmentSlots] = useState([]);
  const [teacherAppointments, setTeacherAppointments] = useState([]);
  const [studentAppointments, setStudentAppointments] = useState([]);

  const [newOfficeRule, setNewOfficeRule] = useState({
    term_name: "Spring Term",
    term_start_date: "2026-02-01",
    term_end_date: "2026-06-30",
    day_of_week: "Monday",
    start_time: "10:00",
    end_time: "12:00",
    slot_duration_minutes: 10,
    location: "Teacher Office",
    meeting_type: "offline",
    approval_required: true,
    is_active: true,
  });

  const [slotRange, setSlotRange] = useState({
    start_date: "2026-05-03",
    end_date: "2026-05-31",
  });

  const [appointmentPurpose, setAppointmentPurpose] = useState("");
  const [requestingSlotKey, setRequestingSlotKey] = useState("");
  const [selectedStudentProfile, setSelectedStudentProfile] = useState(null);
  const [studentProfileLoading, setStudentProfileLoading] = useState(false);
  const [manualAttendanceLoading, setManualAttendanceLoading] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function loadStudentProfile(studentId) {
    setError("");
    setMessage("");
    setStudentProfileLoading(true);

    try {
      const response = await api.get(
        `/teacher/course/${courseId}/students/${studentId}/profile`
      );

      setSelectedStudentProfile(response.data);
    } catch (err) {
      setError("Student profile could not be loaded.");
    } finally {
      setStudentProfileLoading(false);
    }
  }

  async function updateStudentAttendance(sessionId, studentId, currentStatus) {
    setError("");
    setMessage("");

    const nextStatus = currentStatus === "present" ? "absent" : "present";
    const loadingKey = `${sessionId}-${studentId}`;

    setManualAttendanceLoading(loadingKey);

    try {
      await api.post("/teacher/attendance/manual-update", {
        session_id: sessionId,
        student_id: studentId,
        status: nextStatus,
      });

      setMessage(
        nextStatus === "present"
          ? "Attendance marked as present."
          : "Attendance marked as absent."
      );

      await loadStudentProfile(studentId);
      await loadCourseData();
    } catch (err) {
      setError("Attendance could not be updated.");
    } finally {
      setManualAttendanceLoading("");
    }
  }

  async function loadCourseData() {
    setError("");

    try {
      const commonRequests = [
        api.get(`/courses/${courseId}/assignments`),
        api.get(`/courses/${courseId}/announcements`),
        api.get(`/courses/${courseId}/materials`),
      ];

      const [
        assignmentsRes,
        announcementsRes,
        materialsRes,
      ] = await Promise.all(commonRequests);

      setAssignments(assignmentsRes.data);
      setAnnouncements(announcementsRes.data);
      announcementsRes.data.forEach((announcement) => {
        loadAnnouncementComments(announcement.announcement_id);
      });
      setMaterials(materialsRes.data);

      const peopleRes = await api.get(`/courses/${courseId}/people`);
      setCoursePeople(peopleRes.data);

      if (role === "teacher") {
        const studentsRes = await api.get(`/courses/${courseId}/students`);
        setStudents(studentsRes.data);

        const riskRes = await api.get(`/teacher/course/${courseId}/academic-risk-reports`);
        setRiskReports(riskRes.data);

        const teacherId = Number(localStorage.getItem("user_id"));
        setCourseTeacherId(teacherId);

        const rulesRes = await api.get(`/teachers/${teacherId}/office-hours/rules`);
        setOfficeRules(rulesRes.data);

        const appointmentsRes = await api.get("/teacher/appointments");
        setTeacherAppointments(appointmentsRes.data);
      }

      if (role === "student") {
        const reportRes = await api.get(`/student/course/${courseId}/academic-report`);
        setStudentReport(reportRes.data);

        const mySubmissionsRes = await api.get(`/student/course/${courseId}/my-submissions`);
        setMySubmissions(mySubmissionsRes.data);

        const myCoursesRes = await api.get("/student/courses");
        const currentCourse = myCoursesRes.data.find(
          (course) => Number(course.course_id) === Number(courseId)
        );

        if (currentCourse?.teacher_id) {
          setCourseTeacherId(currentCourse.teacher_id);

          const rulesRes = await api.get(
            `/teachers/${currentCourse.teacher_id}/office-hours/rules`
          );
          setOfficeRules(rulesRes.data);
        }

        const myAppointmentsRes = await api.get("/student/appointments");
        setStudentAppointments(myAppointmentsRes.data);
      }

    } catch (err) {
      setError("Course data could not be loaded.");
    }
  }

  async function createAnnouncement(e) {
    e.preventDefault();
    setMessage("");
    setError("");

    try {
      await api.post("/announcements", {
        course_id: Number(courseId),
        title: newAnnouncement.title,
        message: newAnnouncement.message,
      });

      setNewAnnouncement({ title: "", message: "" });
      setMessage("Announcement created.");
      loadCourseData();
    } catch (err) {
      setError("Announcement could not be created.");
    }
  }

  async function loadAnnouncementComments(announcementId) {
    try {
      const response = await api.get(`/announcements/${announcementId}/comments`);

      setAnnouncementComments((prev) => ({
        ...prev,
        [announcementId]: response.data,
      }));
    } catch (err) {
      setError("Comments could not be loaded.");
    }
  }

  async function createAnnouncementComment(announcementId) {
    setMessage("");
    setError("");

    const commentText = commentInputs[announcementId];

    if (!commentText || !commentText.trim()) {
      setError("Comment cannot be empty.");
      return;
    }

    try {
      await api.post("/announcement-comments", {
        announcement_id: announcementId,
        message: commentText,
      });

      setCommentInputs((prev) => ({
        ...prev,
        [announcementId]: "",
      }));

      await loadAnnouncementComments(announcementId);
      setMessage("Comment added.");
    } catch (err) {
      setError("Comment could not be added.");
    }
  }

  async function submitAssignment(assignmentId) {
    setMessage("");
    setError("");

    const selectedFile = submissionFiles[assignmentId];

    if (!submissionContent.trim() && !selectedFile) {
      setError("Please write a submission text or upload a file.");
      return;
    }

    try {
      const formData = new FormData();
      formData.append("assignment_id", assignmentId);
      formData.append("content", submissionContent);

      if (selectedFile) {
        formData.append("file", selectedFile);
      }

      await api.post("/submissions", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      setSubmissionContent("");
      setSubmissionFiles((prev) => ({
        ...prev,
        [assignmentId]: null,
      }));

      setMessage("Assignment submitted successfully.");
      loadCourseData();
    } catch (err) {
      setError("Assignment could not be submitted.");
    }
  }

  async function loadSubmissions(assignment) {
    setMessage("");
    setError("");
    setSelectedAssignment(assignment);

    try {
      const response = await api.get(`/assignments/${assignment.assignment_id}/submissions`);
      setSubmissions(response.data);
    } catch (err) {
      setError("Submissions could not be loaded.");
    }
  }

  async function gradeSubmission(submissionId) {
    setMessage("");
    setError("");

    const gradeValue = grades[submissionId];

    if (gradeValue === undefined || gradeValue === "") {
      setError("Please enter a grade.");
      return;
    }

    try {
      await api.post("/submissions/grade", {
        submission_id: submissionId,
        grade: Number(gradeValue),
      });

      setMessage("Submission graded successfully.");

      if (selectedAssignment) {
        loadSubmissions(selectedAssignment);
      }

      loadCourseData();
    } catch (err) {
      setError("Grade could not be saved. Check max points.");
    }
  }

  async function createMaterial(e) {
    e.preventDefault();
    setMessage("");
    setError("");

    try {
      await api.post("/materials", {
        course_id: Number(courseId),
        title: newMaterial.title,
        material_type: newMaterial.material_type,
        url: newMaterial.url,
        description: newMaterial.description,
      });

      setNewMaterial({
        title: "",
        material_type: "link",
        url: "",
        description: "",
      });

      setMessage("Material added.");
      loadCourseData();
    } catch (err) {
      setError("Material could not be added. URL must start with http:// or https://");
    }
  }

  async function createAssignment(e) {
    e.preventDefault();
    setMessage("");
    setError("");

    try {
      const formData = new FormData();
      formData.append("course_id", Number(courseId));
      formData.append("title", newAssignment.title);
      formData.append("description", newAssignment.description);
      formData.append("due_date_iso", newAssignment.due_date_iso || "");
      formData.append("max_points", Number(newAssignment.max_points));

      if (assignmentFile) {
        formData.append("file", assignmentFile);
      }

      await api.post("/assignments", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      setNewAssignment({
        title: "",
        description: "",
        due_date_iso: "",
        max_points: 100,
      });

      setAssignmentFile(null);
      setMessage("Assignment created.");
      loadCourseData();
    } catch (err) {
      setError("Assignment could not be created.");
    }
  }

  async function startAttendance() {
    setMessage("");
    setError("");
    setAttendanceReport(null);

    try {
      const response = await api.post("/attendance/start", {
        course_id: Number(courseId),
        duration_seconds: 45,
        allowed_radius_m: 400,
      });

      setAttendanceSession(response.data);
      setAttendanceToken(response.data.token);
      setQrScreenOpen(true);

      localStorage.setItem(
        `last_attendance_session_${courseId}`,
        response.data.session_id
      );
      setLastAttendanceSessionId(response.data.session_id);

      setMessage("QR attendance session started.");
    } catch (err) {
      setError("Attendance could not be started.");
    }
  }

  async function refreshAttendanceToken() {
    if (!attendanceSession?.session_id) return;

    try {
      const response = await api.post("/attendance/refresh", {
        session_id: attendanceSession.session_id,
        extend_seconds: 45,
      });

      setAttendanceToken(response.data.token);

      setAttendanceSession((prev) => ({
        ...prev,
        token: response.data.token,
        expires_at: response.data.expires_at,
      }));
    } catch (err) {
      setError("QR could not be refreshed.");
    }
  }

  async function loadAttendanceReport() {
    setMessage("");
    setError("");

    const sessionId =
      attendanceSession?.session_id ||
      lastAttendanceSessionId ||
      localStorage.getItem(`last_attendance_session_${courseId}`);

    if (!sessionId) {
      setError("No attendance session found for this course yet.");
      return;
    }

    try {
      const response = await api.get(`/attendance/${sessionId}/report`);
      setAttendanceReport(response.data);
      setMessage("Attendance report loaded.");
    } catch (err) {
      setError("Attendance report could not be loaded.");
    }
  }

  async function loadAttendanceSessions() {
    setMessage("");
    setError("");

    try {
      const response = await api.get(`/courses/${courseId}/attendance-sessions`);
      setAttendanceSessions(response.data);
      setShowSessionHistory((prev) => !prev);
    } catch (err) {
      setError("Attendance session history could not be loaded.");
    }
  }

  async function loadSpecificAttendanceReport(sessionId) {
    setMessage("");
    setError("");

    try {
      const response = await api.get(`/attendance/${sessionId}/report`);
      setAttendanceReport(response.data);
      setMessage("Attendance report loaded.");
    } catch (err) {
      setError("Attendance report could not be loaded.");
    }
  }

  async function endAttendanceSession() {
    setMessage("");
    setError("");

    const sessionId =
      attendanceSession?.session_id ||
      lastAttendanceSessionId ||
      localStorage.getItem(`last_attendance_session_${courseId}`);

    if (!sessionId) {
      setError("No active attendance session found.");
      return;
    }

    try {
      await api.post("/attendance/end", {
        session_id: Number(sessionId),
      });

      const response = await api.get(`/attendance/${sessionId}/report`);

      setAttendanceReport(response.data);
      setQrScreenOpen(false);
      setAttendanceToken("");
      setAttendanceSession(null);
      setMessage("Attendance session ended. Final report updated.");
    } catch (err) {
      setError("Attendance session could not be ended.");
    }
  }


  async function submitAttendanceWithLocation(scannedText) {
    setMessage("");
    setError("");
    setScanError("");

    let scannedToken = scannedText;

    try {
      const url = new URL(scannedText);
      scannedToken = url.searchParams.get("token") || scannedText;
    } catch {
      scannedToken = scannedText;
    }

    if (!scannedToken) {
      setIsSubmittingAttendance(false);
      setScanError("QR code could not be read.");
      return;
    }

    if (!navigator.geolocation) {
      setIsSubmittingAttendance(false);
      setScanError("This device does not support location services.");
      return;
    }

    setScanResult("QR scanned successfully. Waiting for location permission...");

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          setScanResult("Location received. Submitting attendance...");

          const response = await api.post("/attendance/mark", {
            token: scannedToken,
            lat: position.coords.latitude,
            lon: position.coords.longitude,
            accuracy_m: position.coords.accuracy,
          });

          setIsSubmittingAttendance(false);

          if (response.data.message === "Already submitted") {
            setScanResult(
              `Attendance was already submitted before. Status: ${response.data.status}. Distance: ${response.data.distance_m} m`
            );
            setScanError("");
            setMessage("Attendance was already submitted.");
          } else if (response.data.status === "present") {
            setScanResult(
              `Attendance successfully recorded. Distance: ${response.data.distance_m} m`
            );
            setScanError("");
            setMessage("Attendance successfully recorded.");
          } else if (response.data.status === "rejected") {
            setScanResult(null);
            setScanError(
              `Attendance rejected. You are outside the allowed area. Distance: ${response.data.distance_m} m`
            );
          } else {
            setScanResult(`Attendance result: ${response.data.status}`);
          }


          loadCourseData();
        } catch (err) {
          setIsSubmittingAttendance(false);
          setScanResult(null);
          setScanError(
            "Attendance could not be submitted. The QR code may be expired or the session may be closed."
          );
        }
      },
      () => {
        setIsSubmittingAttendance(false);
        setScanResult(null);
        setScanError("Location permission is required for attendance.");
      },
      {
        enableHighAccuracy: false,
        timeout: 15000,
        maximumAge: 5000,
      }
    );
  }

  async function startQrScanner() {
    setScanResult(null);
    setScanError("");
    setIsScanning(true);
    setIsSubmittingAttendance(false);
    scanLockRef.current = false;

    if (!window.isSecureContext) {
      setIsScanning(false);
      setScanError(
        "Camera requires a secure HTTPS connection. Please open the app using the ngrok HTTPS link."
      );
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setIsScanning(false);
      setScanError("Camera API is not supported on this browser.");
      return;
    }

    try {
      const permissionStream = await navigator.mediaDevices.getUserMedia({
        video: true,
      });

      permissionStream.getTracks().forEach((track) => track.stop());
    } catch (permissionError) {
      console.log("Camera permission error:", permissionError);

      setIsScanning(false);
      setScanError(
        "Camera permission was blocked or could not be requested. Please allow camera permission from browser site settings and reload the page."
      );
      return;
    }

    if (scannerRef.current) {
      await stopQrScanner();
    }

    const scanner = new Html5Qrcode("qr-reader");
    scannerRef.current = scanner;

    try {
      const cameras = await Html5Qrcode.getCameras();

      if (!cameras || cameras.length === 0) {
        setIsScanning(false);
        setScanError("No camera was found on this device.");
        return;
      }

      const backCamera =
        cameras.find((camera) =>
          camera.label.toLowerCase().includes("back")
        ) ||
        cameras.find((camera) =>
          camera.label.toLowerCase().includes("rear")
        ) ||
        cameras[cameras.length - 1];

      await scanner.start(
        backCamera.id,
        {
          fps: 5,
          qrbox: { width: 220, height: 220 },
        },
        async (decodedText) => {
          if (scanLockRef.current) return;

          scanLockRef.current = true;
          setIsSubmittingAttendance(true);
          setScanResult("QR code scanned. Checking your location...");

          await stopQrScanner();

          setTimeout(() => {
            submitAttendanceWithLocation(decodedText);
          }, 700);
        },
        () => { }
      );
    } catch (err) {
      console.log("QR scanner error:", err);

      setIsScanning(false);
      setScanError(
        "Camera could not be opened. Please close other camera apps, allow browser camera permission, and reload the page."
      );
    }
  }

  async function stopQrScanner() {
    if (scannerRef.current) {
      try {
        await scannerRef.current.stop();
      } catch (err) {
        console.log("Scanner stop error:", err);
      }

      try {
        await scannerRef.current.clear();
      } catch (err) {
        console.log("Scanner clear error:", err);
      }

      scannerRef.current = null;
    }

    setIsScanning(false);
  }


  async function createOfficeRule(e) {
    e.preventDefault();
    setMessage("");
    setError("");

    try {
      await api.post("/office-hours/rules", {
        term_name: newOfficeRule.term_name,
        term_start_date: newOfficeRule.term_start_date,
        term_end_date: newOfficeRule.term_end_date,
        day_of_week: newOfficeRule.day_of_week,
        start_time: newOfficeRule.start_time,
        end_time: newOfficeRule.end_time,
        slot_duration_minutes: Number(newOfficeRule.slot_duration_minutes),
        location: newOfficeRule.location,
        meeting_type: newOfficeRule.meeting_type,
        approval_required: newOfficeRule.approval_required,
        is_active: newOfficeRule.is_active,
      });

      setMessage("Office hour rule created.");
      loadCourseData();
    } catch (err) {
      setError("Office hour rule could not be created. Check day and time fields.");
    }
  }

  async function loadAppointmentSlots() {
    setMessage("");
    setError("");

    if (!courseTeacherId) {
      setError("Teacher information could not be found.");
      return;
    }

    try {
      const response = await api.get(
        `/teachers/${courseTeacherId}/appointment-slots`,
        {
          params: {
            start_date: slotRange.start_date,
            end_date: slotRange.end_date,
          },
        }
      );

      setAppointmentSlots(response.data.slots);
    } catch (err) {
      setError("Appointment slots could not be loaded.");
    }
  }

  async function requestAppointment(slot) {
    setMessage("");
    setError("");

    if (!appointmentPurpose.trim()) {
      setError("Please write a purpose for the appointment.");
      return;
    }

    const slotKey = getSlotKey(slot);
    setRequestingSlotKey(slotKey);

    try {
      await api.post("/appointments", {
        rule_id: Number(slot.rule_id),
        appointment_start_iso: slot.start,
        purpose: appointmentPurpose.trim(),
      });

      setAppointmentPurpose("");
      setMessage("Appointment request sent. Waiting for teacher approval.");

      const myAppointmentsRes = await api.get("/student/appointments");
      setStudentAppointments(myAppointmentsRes.data);

      await loadAppointmentSlots();
    } catch (err) {
      console.log("Appointment request error:", err.response?.data || err);

      setError(
        err.response?.data?.detail ||
        "Appointment request could not be created. This slot may already be booked."
      );
    } finally {
      setRequestingSlotKey("");
    }
  }

  async function decideAppointment(appointmentId, action) {
    setMessage("");
    setError("");

    try {
      await api.post(`/appointments/${appointmentId}/decision`, {
        action: action,
        teacher_response_note:
          action === "approve"
            ? "Your appointment request has been approved."
            : "Your appointment request has been rejected.",
      });

      setMessage(`Appointment ${action}d.`);
      loadCourseData();
    } catch (err) {
      setError("Appointment decision could not be saved.");
    }
  }

  async function cancelAppointment(appointmentId) {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this appointment?"
    );

    if (!confirmed) {
      return;
    }

    setMessage("");
    setError("");

    try {
      await api.post(`/appointments/${appointmentId}/cancel`, {
        cancel_note: "Appointment cancelled by user.",
      });

      setMessage("Appointment cancelled successfully.");
      loadCourseData();

      if (role === "student") {
        loadAppointmentSlots();
      }
    } catch (err) {
      setError("Appointment could not be cancelled.");
    }
  }

  useEffect(() => {
    loadCourseData();
  }, [courseId]);

  useEffect(() => {
    if (role !== "teacher") return;
    if (!attendanceSession?.session_id) return;
    if (!qrScreenOpen) return;

    const intervalId = setInterval(() => {
      refreshAttendanceToken();
    }, 5000);

    return () => clearInterval(intervalId);
  }, [role, attendanceSession?.session_id, qrScreenOpen]);

  useEffect(() => {
    return () => {
      stopQrScanner();
    };
  }, []);

  function getShortText(text, maxLength = 140) {
    if (!text) return "";

    if (text.length <= maxLength) {
      return text;
    }

    return text.slice(0, maxLength) + "...";
  }

  function getSlotKey(slot) {
    return `${slot.rule_id}-${slot.start}`;
  }

  function getStudentAppointmentForSlot(slot) {
    return studentAppointments.find((appointment) => {
      const appointmentTime = new Date(
        appointment.appointment_start || appointment.appointment_start_iso
      ).getTime();

      const slotTime = new Date(slot.start).getTime();

      return (
        Number(appointment.rule_id) === Number(slot.rule_id) &&
        appointmentTime === slotTime &&
        canCancelAppointment(appointment)
      );
    });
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

  const naturalCompare = (a, b) =>
    String(a || "").localeCompare(String(b || ""), undefined, {
      numeric: true,
      sensitivity: "base",
    });

  const filteredAndSortedStudents = (coursePeople?.students || [])
    .filter((student) => {
      const searchText = peopleSearch.toLowerCase();

      return (
        student.full_name?.toLowerCase().includes(searchText) ||
        student.email?.toLowerCase().includes(searchText) ||
        student.section_name?.toLowerCase().includes(searchText)
      );
    })
    .sort((a, b) => {
      const nameA = a.full_name || "";
      const nameB = b.full_name || "";
      const emailA = a.email || "";
      const emailB = b.email || "";
      const sectionA = a.section_name || "";
      const sectionB = b.section_name || "";

      if (peopleSortBy === "name_az") {
        return naturalCompare(nameA, nameB);
      }

      if (peopleSortBy === "name_za") {
        return naturalCompare(nameB, nameA);
      }

      if (peopleSortBy === "email_az") {
        return naturalCompare(emailA, emailB);
      }

      if (peopleSortBy === "section_az") {
        return naturalCompare(sectionA, sectionB);
      }

      return 0;
    });

  return (
    <div className="course-page">
      <div className="course-topbar">
        <button className="ghost-button" onClick={() => navigate("/dashboard")}>
          ← Back
        </button>

        <div>
          <p className="eyebrow">Course</p>
          <h1>Course #{courseId}</h1>
        </div>
      </div>

      <div className="course-hero">
        <h2>
          {studentReport?.course_title ||
            riskReports?.course_title ||
            "Smart Classroom Course"}
        </h2>
        <p>
          Stream, classwork, people, attendance, materials, and academic reports. All in one!
        </p>
      </div>

      <div className="tabs">
        <button onClick={() => setActiveTab("stream")} className={activeTab === "stream" ? "active" : ""}>
          Stream
        </button>
        <button onClick={() => setActiveTab("classwork")} className={activeTab === "classwork" ? "active" : ""}>
          Classwork
        </button>
        <button onClick={() => setActiveTab("people")} className={activeTab === "people" ? "active" : ""}>
          People
        </button>
        <button onClick={() => setActiveTab("attendance")} className={activeTab === "attendance" ? "active" : ""}>
          Attendance
        </button>
        <button onClick={() => setActiveTab("materials")} className={activeTab === "materials" ? "active" : ""}>
          Materials
        </button>
        <button onClick={() => setActiveTab("officeHours")} className={activeTab === "officeHours" ? "active" : ""}>
          Office Hours
        </button>
        <button onClick={() => setActiveTab("risk")} className={activeTab === "risk" ? "active" : ""}>
          Academic Risk
        </button>
      </div>

      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}

      {activeTab === "stream" && selectedAnnouncement && (
        <section className="announcement-detail-page">
          <button
            type="button"
            className="ghost-button detail-back-button"
            onClick={() => setSelectedAnnouncement(null)}
          >
            ← Back to stream
          </button>

          <div className="announcement-detail-card">
            <div className="announcement-detail-header">
              <div className="post-avatar">A</div>

              <div>
                <p className="eyebrow">Announcement</p>
                <h2>{selectedAnnouncement.title}</h2>
                <p className="muted">
                  {new Date(selectedAnnouncement.created_at).toLocaleString()}
                </p>
              </div>
            </div>

            <p className="announcement-detail-message">
              {selectedAnnouncement.message}
            </p>

            <div className="comments-box detail-comments-box">
              <h3>Class comments</h3>

              {(announcementComments[selectedAnnouncement.announcement_id] || [])
                .length === 0 && (
                  <p className="muted">No comments yet.</p>
                )}

              {(announcementComments[selectedAnnouncement.announcement_id] || []).map(
                (comment) => (
                  <div className="comment-card" key={comment.comment_id}>
                    <strong>
                      {comment.user_name}{" "}
                      <span className="muted">({comment.user_role})</span>
                    </strong>

                    <p>{comment.message}</p>

                    <span className="muted">
                      {new Date(comment.created_at).toLocaleString()}
                    </span>
                  </div>
                )
              )}

              <div className="comment-input-row">
                <input
                  placeholder="Add class comment..."
                  value={commentInputs[selectedAnnouncement.announcement_id] || ""}
                  onChange={(e) =>
                    setCommentInputs((prev) => ({
                      ...prev,
                      [selectedAnnouncement.announcement_id]: e.target.value,
                    }))
                  }
                />

                <button
                  type="button"
                  onClick={() =>
                    createAnnouncementComment(selectedAnnouncement.announcement_id)
                  }
                >
                  Comment
                </button>
              </div>
            </div>
          </div>
        </section>
      )}

      {activeTab === "stream" && !selectedAnnouncement && (
        <section className="content-layout">
          <div className="main-column">
            {role === "teacher" && (
              <div className="panel">
                <h3>Create Announcement</h3>

                <form onSubmit={createAnnouncement}>
                  <input
                    placeholder="Announcement title"
                    value={newAnnouncement.title}
                    onChange={(e) =>
                      setNewAnnouncement({
                        ...newAnnouncement,
                        title: e.target.value,
                      })
                    }
                  />

                  <textarea
                    placeholder="Write something to your class..."
                    value={newAnnouncement.message}
                    onChange={(e) =>
                      setNewAnnouncement({
                        ...newAnnouncement,
                        message: e.target.value,
                      })
                    }
                  />

                  <button type="submit">Post</button>
                </form>
              </div>
            )}

            {announcements.map((item) => {
              const comments = announcementComments[item.announcement_id] || [];

              return (
                <div
                  className="post-card announcement-card classroom-feed-card"
                  key={item.announcement_id}
                  onClick={() => setSelectedAnnouncement(item)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      setSelectedAnnouncement(item);
                    }
                  }}
                >
                  <div className="post-avatar">A</div>

                  <div className="post-body">
                    <div className="announcement-header">
                      <div>
                        <h3>{item.title}</h3>
                        <span className="muted">
                          {new Date(item.created_at).toLocaleString()}
                        </span>
                      </div>

                      <span className="comment-count-badge">
                        {comments.length} comments
                      </span>
                    </div>

                    <p className="announcement-message collapsed">
                      {getShortText(item.message)}
                    </p>

                    <p className="muted open-detail-hint">
                      Click to open announcement
                    </p>
                  </div>
                </div>
              );
            })}

            {announcements.length === 0 && (
              <div className="empty-state">No announcements yet.</div>
            )}
          </div>

          <aside className="side-column">
            <div className="panel">
              <h3>Upcoming</h3>
              {assignments.slice(0, 3).map((a) => (
                <p key={a.assignment_id}>{a.title}</p>
              ))}
              {assignments.length === 0 && <p className="muted">No upcoming work.</p>}
            </div>
          </aside>
        </section>
      )}

      {activeTab === "classwork" && (
        <section className="content-layout">
          <div className="main-column">
            {role === "teacher" && (
              <div className="panel">
                <h3>Create Assignment</h3>

                <form onSubmit={createAssignment}>
                  <input
                    placeholder="Assignment title"
                    value={newAssignment.title}
                    onChange={(e) =>
                      setNewAssignment({
                        ...newAssignment,
                        title: e.target.value,
                      })
                    }
                  />

                  <textarea
                    placeholder="Instructions"
                    value={newAssignment.description}
                    onChange={(e) =>
                      setNewAssignment({
                        ...newAssignment,
                        description: e.target.value,
                      })
                    }
                  />

                  <input
                    type="datetime-local"
                    value={newAssignment.due_date_iso}
                    onChange={(e) =>
                      setNewAssignment({
                        ...newAssignment,
                        due_date_iso: e.target.value,
                      })
                    }
                  />

                  <input
                    type="number"
                    value={newAssignment.max_points}
                    onChange={(e) =>
                      setNewAssignment({
                        ...newAssignment,
                        max_points: e.target.value,
                      })
                    }
                  />

                  <label>Assignment File</label>
                  <input
                    type="file"
                    accept=".pdf,.doc,.docx,.txt,.png,.jpg,.jpeg"
                    onChange={(e) => setAssignmentFile(e.target.files[0])}
                  />

                  <button type="submit">Create Assignment</button>
                </form>
              </div>
            )}

            {assignments.map((assignment) => (
              <div className="assignment-card" key={assignment.assignment_id}>
                <div className="assignment-icon">📝</div>

                <div className="assignment-content">
                  <h3>{assignment.title}</h3>
                  <p>{assignment.description || "No description"}</p>

                  {assignment.file_url && (
                    <p>
                      <a
                        href={`http://localhost:8000${assignment.file_url}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        📎 {assignment.file_name || "Open assignment file"}
                      </a>
                    </p>
                  )}

                  <div className="assignment-meta">
                    <span>
                      Due:{" "}
                      {assignment.due_date
                        ? new Date(assignment.due_date).toLocaleString()
                        : "No due date"}
                    </span>

                    <span>{assignment.max_points} pts</span>
                  </div>

                  {role === "student" && (
                    <div className="student-submit-box">
                      <textarea
                        placeholder="Write your submission here..."
                        value={selectedAssignment?.assignment_id === assignment.assignment_id ? submissionContent : ""}
                        onFocus={() => setSelectedAssignment(assignment)}
                        onChange={(e) => {
                          setSelectedAssignment(assignment);
                          setSubmissionContent(e.target.value);
                        }}
                      />
                      <input
                        type="file"
                        accept=".pdf,.doc,.docx,.txt,.png,.jpg,.jpeg"
                        onChange={(e) =>
                          setSubmissionFiles((prev) => ({
                            ...prev,
                            [assignment.assignment_id]: e.target.files[0],
                          }))
                        }
                      />

                      <button onClick={() => submitAssignment(assignment.assignment_id)}>
                        Submit Assignment
                      </button>
                    </div>
                  )}

                  {role === "student" && (
                    <div className="my-work-box">
                      <h4>Your work</h4>

                      {mySubmissions.find(
                        (item) => item.assignment_id === assignment.assignment_id
                      )?.submitted ? (
                        <>
                          <p>
                            Status: <strong>Submitted</strong>
                          </p>

                          <p>
                            Grade:{" "}
                            <strong>
                              {mySubmissions.find(
                                (item) => item.assignment_id === assignment.assignment_id
                              )?.grade ?? "Not graded yet"}
                            </strong>
                            {" / "}
                            {assignment.max_points}
                          </p>

                          {mySubmissions.find(
                            (item) => item.assignment_id === assignment.assignment_id
                          )?.submission_file_url && (
                              <p>
                                <a
                                  href={`http://localhost:8000${mySubmissions.find(
                                    (item) => item.assignment_id === assignment.assignment_id
                                  ).submission_file_url
                                    }`}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  📎 My submitted file
                                </a>
                              </p>
                            )}
                        </>
                      ) : (
                        <p className="muted">Not submitted yet.</p>
                      )}
                    </div>
                  )}

                  {role === "teacher" && (
                    <button
                      className="secondary"
                      onClick={() => loadSubmissions(assignment)}
                    >
                      View Submissions
                    </button>
                  )}
                </div>
              </div>
            ))}

            {assignments.length === 0 && (
              <div className="empty-state">No assignments yet.</div>
            )}
          </div>

          {role === "teacher" && (
            <aside className="side-column">
              <div className="panel">
                <h3>Submissions</h3>

                {!selectedAssignment && (
                  <p className="muted">Select an assignment to view submissions.</p>
                )}

                {selectedAssignment && (
                  <>
                    <p className="muted">
                      Assignment: <strong>{selectedAssignment.title}</strong>
                    </p>

                    {submissions.length === 0 && (
                      <p className="muted">No submissions yet.</p>
                    )}

                    {submissions.map((submission) => (
                      <div className="submission-card" key={submission.submission_id}>
                        <p>
                          <strong>
                            {submission.student_name || `Student #${submission.student_id}`}
                          </strong>
                        </p>

                        {submission.student_email && (
                          <p className="muted">{submission.student_email}</p>
                        )}

                        <p>{submission.content || "No text submission."}</p>

                        {submission.file_url && (
                          <p>
                            <a
                              href={`http://localhost:8000${submission.file_url}`}
                              target="_blank"
                              rel="noreferrer"
                            >
                              📎 {submission.file_name || "Open submitted file"}
                            </a>
                          </p>
                        )}

                        <p className="muted">
                          Submitted: {new Date(submission.submitted_at).toLocaleString()}
                        </p>

                        <p>
                          Current Grade:{" "}
                          <strong>{submission.grade ?? "Not graded"}</strong>
                        </p>


                        <div className="grade-row">
                          <input
                            type="number"
                            placeholder="Grade"
                            value={grades[submission.submission_id] || ""}
                            onChange={(e) =>
                              setGrades({
                                ...grades,
                                [submission.submission_id]: e.target.value,
                              })
                            }
                          />

                          <button onClick={() => gradeSubmission(submission.submission_id)}>
                            Save
                          </button>
                        </div>
                      </div>
                    ))}
                  </>
                )}
              </div>
            </aside>
          )}
        </section>
      )}

      {activeTab === "people" && (
        <section className="content-layout">
          <div className="main-column">
            <div className="panel">
              <h3>Teacher</h3>

              {coursePeople?.teacher ? (
                <div className="people-profile-card teacher-profile">
                  <div className="profile-avatar">
                    {coursePeople.teacher.full_name?.charAt(0)}
                  </div>

                  <div>
                    <h3>{coursePeople.teacher.full_name}</h3>
                    <p>{coursePeople.teacher.email}</p>
                    <p className="muted">Course Teacher</p>
                  </div>
                </div>
              ) : (
                <p className="muted">Teacher information could not be loaded.</p>
              )}
            </div>

            <div className="panel">
              <div className="people-panel-header">
                <div>
                  <h3>Students</h3>
                  <p className="muted">
                    Students enrolled in this course are listed below.
                  </p>
                </div>

                <span className="people-count-badge">
                  {filteredAndSortedStudents.length} students
                </span>
              </div>

              <div className="people-filter-row">
                <input
                  type="text"
                  placeholder="Search by name, email, or section..."
                  value={peopleSearch}
                  onChange={(e) => setPeopleSearch(e.target.value)}
                />

                <select
                  value={peopleSortBy}
                  onChange={(e) => setPeopleSortBy(e.target.value)}
                >
                  <option value="name_az">Name A-Z</option>
                  <option value="name_za">Name Z-A</option>
                  <option value="email_az">Email A-Z</option>
                  <option value="section_az">Section A-Z</option>
                </select>
              </div>

              {!coursePeople?.students || coursePeople.students.length === 0 ? (
                <div className="empty-state">No students found for this course.</div>
              ) : filteredAndSortedStudents.length === 0 ? (
                <div className="empty-state">No student matches your search.</div>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Email</th>
                      <th>Section</th>
                      {role === "teacher" && <th>Profile</th>}
                    </tr>
                  </thead>

                  <tbody>
                    {filteredAndSortedStudents.map((student) => (
                      <tr
                        key={student.id}
                        className={role === "teacher" ? "clickable-student-row" : ""}
                        onClick={() => {
                          if (role === "teacher") {
                            loadStudentProfile(student.id);
                          }
                        }}
                      >
                        <td>
                          <strong>{student.full_name}</strong>
                        </td>
                        <td>{student.email}</td>
                        <td>{student.section_name || "-"}</td>

                        {role === "teacher" && (
                          <td>
                            <button
                              type="button"
                              className="secondary small-action-button"
                              onClick={(e) => {
                                e.stopPropagation();
                                loadStudentProfile(student.id);
                              }}
                            >
                              View Profile
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

          </div>
          {role === "teacher" && (
            <div className="panel student-profile-panel">
              <div className="student-profile-header">
                <div>
                  <h3>Student Profile</h3>
                  <p className="muted">
                    Click a student to view attendance sessions and assignment performance.
                  </p>
                </div>

                {selectedStudentProfile && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => setSelectedStudentProfile(null)}
                  >
                    Close
                  </button>
                )}
              </div>

              {studentProfileLoading && (
                <div className="empty-state">Loading student profile...</div>
              )}

              {!studentProfileLoading && !selectedStudentProfile && (
                <div className="empty-state">
                  No student selected yet.
                </div>
              )}

              {!studentProfileLoading && selectedStudentProfile && (
                <>
                  <div className="profile-summary-card">
                    <div className="profile-avatar large-avatar">
                      {selectedStudentProfile.student.full_name?.charAt(0)}
                    </div>

                    <div>
                      <h2>{selectedStudentProfile.student.full_name}</h2>
                      <p>{selectedStudentProfile.student.email}</p>
                      <p className="muted">
                        Section: {selectedStudentProfile.student.section_name || "-"}
                      </p>
                    </div>
                  </div>

                  <div className="stats-grid">
                    <div className="stat-card">
                      <span>Attendance</span>
                      <strong>
                        {
                          selectedStudentProfile.academic_report.selected_course_metrics
                            .attendance.attendance_percent
                        }
                        %
                      </strong>
                    </div>

                    <div className="stat-card">
                      <span>Present</span>
                      <strong>
                        {
                          selectedStudentProfile.academic_report.selected_course_metrics
                            .attendance.present_sessions
                        }
                        /
                        {
                          selectedStudentProfile.academic_report.selected_course_metrics
                            .attendance.total_sessions
                        }
                      </strong>
                    </div>

                    <div className="stat-card">
                      <span>Average Grade</span>
                      <strong>
                        {selectedStudentProfile.academic_report.selected_course_metrics
                          .avg_assignment_grade ?? "-"}
                      </strong>
                    </div>

                    <div className="stat-card">
                      <span>Course Status</span>
                      <strong>
                        <span
                          className={`risk-pill ${selectedStudentProfile.academic_report.course_risk_status}`}
                        >
                          {selectedStudentProfile.academic_report.course_risk_label || "Unknown"}
                        </span>
                      </strong>
                    </div>

                    <div className="stat-card">
                      <span>Overall Risk</span>
                      <strong>
                        <span
                          className={`risk-pill ${selectedStudentProfile.academic_report.overall_model_prediction}`}
                        >
                          {selectedStudentProfile.academic_report.overall_model_prediction ||
                            "Unknown"}
                        </span>
                      </strong>
                    </div>
                    <div className="student-risk-explanation">
                      <p>
                        <strong>Course Status:</strong>{" "}
                        {selectedStudentProfile.academic_report.course_risk_reason}
                      </p>

                      <p>
                        <strong>Course Recommendation:</strong>{" "}
                        {selectedStudentProfile.academic_report.course_recommendation}
                      </p>

                      <p>
                        <strong>Overall Academic Status:</strong>{" "}
                        {selectedStudentProfile.academic_report.overall_academic_status}
                      </p>

                      <p>
                        <strong>Overall Recommendation:</strong>{" "}
                        {selectedStudentProfile.academic_report.overall_recommendation}
                      </p>
                    </div>
                  </div>

                  <div className="student-detail-section">
                    <h4>Attendance Sessions</h4>
                    <p className="muted">
                      Click the circle to manually mark the student as present or absent.
                    </p>

                    {selectedStudentProfile.attendance_sessions.length === 0 && (
                      <div className="empty-state">No attendance session found.</div>
                    )}

                    <div className="attendance-session-grid">
                      {selectedStudentProfile.attendance_sessions.map((session) => {
                        const loadingKey = `${session.session_id}-${selectedStudentProfile.student.id}`;
                        const isPresent = session.status === "present";

                        return (
                          <button
                            type="button"
                            key={session.session_id}
                            className={`attendance-circle-card ${isPresent ? "present" : "absent"
                              }`}
                            disabled={manualAttendanceLoading === loadingKey}
                            onClick={() =>
                              updateStudentAttendance(
                                session.session_id,
                                selectedStudentProfile.student.id,
                                session.status
                              )
                            }
                          >
                            <span className="attendance-circle">
                              {manualAttendanceLoading === loadingKey
                                ? "..."
                                : isPresent
                                  ? "✓"
                                  : "×"}
                            </span>

                            <strong>Session #{session.session_id}</strong>

                            <small>
                              {new Date(session.started_at).toLocaleString()}
                            </small>

                            <em>{isPresent ? "Present" : "Absent"}</em>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="student-detail-section">
                    <h4>Assignment Performance</h4>

                    {selectedStudentProfile.assignment_results.length === 0 && (
                      <div className="empty-state">No assignment found.</div>
                    )}

                    {selectedStudentProfile.assignment_results.length > 0 && (
                      <table>
                        <thead>
                          <tr>
                            <th>Assignment</th>
                            <th>Submission</th>
                            <th>Grade</th>
                            <th>Max</th>
                            <th>Submitted At</th>
                            <th>File</th>
                          </tr>
                        </thead>

                        <tbody>
                          {selectedStudentProfile.assignment_results.map((item) => (
                            <tr key={item.assignment_id}>
                              <td>{item.title}</td>

                              <td>
                                {item.submitted ? (
                                  <strong>Submitted</strong>
                                ) : (
                                  <span className="muted">Not submitted</span>
                                )}
                              </td>

                              <td>{item.grade ?? "Not graded"}</td>
                              <td>{item.max_points}</td>

                              <td>
                                {item.submitted_at
                                  ? new Date(item.submitted_at).toLocaleString()
                                  : "-"}
                              </td>

                              <td>
                                {item.file_url ? (
                                  <a
                                    href={`http://localhost:8000${item.file_url}`}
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
                </>
              )}
            </div>
          )}
          <aside className="side-column">
            <div className="panel">
              <h3>Course Info</h3>

              <p>
                <strong>Course:</strong>{" "}
                {coursePeople?.course_title ||
                  studentReport?.course_title ||
                  riskReports?.course_title ||
                  "-"}
              </p>

              <p>
                <strong>Course ID:</strong> {courseId}
              </p>

              <p>
                <strong>Total Students:</strong>{" "}
                {coursePeople?.students?.length ?? 0}
              </p>

              {role === "student" && studentReport && (
                <p>
                  <strong>Your Section:</strong>{" "}
                  {studentReport.section_name || "-"}
                </p>
              )}
            </div>
          </aside>
        </section>
      )}

      {activeTab === "attendance" && (
        <section className="content-layout">
          <div className="main-column">
            {role === "teacher" && (
              <div className="panel">
                <h3>QR Attendance Session</h3>
                <p className="muted">
                  Start a QR-based attendance session. The QR code refreshes automatically every 5 seconds.
                </p>

                <div className="button-row">
                  <button onClick={startAttendance}>
                    Start QR Attendance
                  </button>

                  <button
                    className="secondary"
                    onClick={loadAttendanceReport}
                  >
                    Load Report
                  </button>

                  <button
                    className="secondary"
                    onClick={loadAttendanceSessions}
                  >
                    Report History
                  </button>

                  <button
                    className="danger-button"
                    onClick={endAttendanceSession}
                  >
                    End Session
                  </button>
                </div>
              </div>
            )}

            {role === "teacher" && qrScreenOpen && attendanceToken && (
              <div className="qr-full-panel">
                <div className="qr-header">
                  <div>
                    <h2>Scan for Attendance</h2>
                    <p>
                      Students scan this QR code with their phone. The QR code refreshes every 5 seconds.
                    </p>
                  </div>

                  <button
                    className="secondary"
                    onClick={() => setQrScreenOpen(false)}
                  >
                    Hide QR
                  </button>
                </div>

                <div className="qr-center">
                  <QRCodeCanvas
                    value={`${window.location.origin}/scan-attendance?token=${encodeURIComponent(attendanceToken)}`}
                    size={300}
                    includeMargin={true}
                  />
                </div>

                <p className="qr-note">
                  The token is hidden for security. Students must scan the QR code.
                </p>
              </div>
            )}

            {role === "teacher" && showSessionHistory && (
              <div className="panel">
                <h3>Attendance Session History</h3>
                <p className="muted">
                  Select a previous attendance session to view its report.
                </p>

                {attendanceSessions.length === 0 && (
                  <p className="muted">No previous attendance sessions found.</p>
                )}

                {attendanceSessions.map((session) => (
                  <div className="session-history-row" key={session.session_id}>
                    <div>
                      <strong>Session #{session.session_id}</strong>
                      <p className="muted">
                        Started: {new Date(session.started_at).toLocaleString()}
                      </p>
                      <p className="muted">
                        Status: {session.is_active ? "Active" : "Ended"}
                      </p>
                    </div>

                    <button onClick={() => loadSpecificAttendanceReport(session.session_id)}>
                      View Report
                    </button>
                  </div>
                ))}
              </div>
            )}

            {role === "student" && (
              <div className="student-attendance-screen">
                <div className="scanner-top">
                  <div className="scanner-title">
                    <span className="scanner-logo">▦</span>
                    <div>
                      <h2>SmartClass</h2>
                      <p>Attendance System</p>
                    </div>
                  </div>

                  <span className="live-pill">● LIVE</span>
                </div>

                {!scanResult && !scanError && (
                  <>
                    <button className="scanner-refresh-button" onClick={startQrScanner}>
                      ↻ Open Camera
                    </button>

                    <div className="phone-scanner-card">
                      <div id="qr-reader" className="qr-reader-box"></div>

                      {!isScanning && (
                        <p className="camera-closed-text">Camera is closed. Press Open Camera.</p>
                      )}

                      {isScanning && (
                        <div className="scanner-bottom-text">
                          <strong>Bring the QR Code into the Frame</strong>
                          <span>It will be scanned automatically</span>
                        </div>
                      )}
                    </div>
                  </>
                )}

                {isSubmittingAttendance && (
                  <div className="attendance-result-card pending">
                    <span className="status-badge pending">CHECKING</span>
                    <h2>Checking Attendance...</h2>
                    <p>Please allow location permission if requested.</p>
                  </div>
                )}

                {scanResult && !isSubmittingAttendance && (
                  <div className="attendance-result-card success-card">
                    <span className="status-badge success">SUCCESS</span>
                    <h2>Attendance Recorded</h2>
                    <p>{scanResult}</p>

                    <button
                      className="secondary"
                      onClick={() => {
                        setScanResult(null);
                        setScanError("");
                        scanLockRef.current = false;
                      }}
                    >
                      Scan Again
                    </button>
                  </div>
                )}

                {scanError && (
                  <div className="attendance-result-card error-card">
                    <span className="status-badge error">FAILED</span>
                    <h2>Attendance Failed</h2>
                    <p>{scanError}</p>

                    <button
                      onClick={() => {
                        setScanResult(null);
                        setScanError("");
                        scanLockRef.current = false;

                        setTimeout(() => {
                          startQrScanner();
                        }, 300);
                      }}
                    >
                      Try Again
                    </button>
                  </div>
                )}
              </div>
            )}
            {attendanceReport && (
              <div className="panel">
                <h3>Attendance Report</h3>

                <div className="stats-grid">
                  <div className="stat-card">
                    <span>Total</span>
                    <strong>{attendanceReport.total_enrolled}</strong>
                  </div>

                  <div className="stat-card">
                    <span>Present</span>
                    <strong>{attendanceReport.present_count}</strong>
                  </div>

                  <div className="stat-card">
                    <span>Rejected</span>
                    <strong>{attendanceReport.rejected_count}</strong>
                  </div>

                  <div className="stat-card">
                    <span>Absent</span>
                    <strong>{attendanceReport.absent_count}</strong>
                  </div>

                  <div className="stat-card">
                    <span>Attendance</span>
                    <strong>{attendanceReport.attendance_percentage}%</strong>
                  </div>
                </div>

                <h4>Section Report</h4>

                <table>
                  <thead>
                    <tr>
                      <th>Section</th>
                      <th>Total</th>
                      <th>Present</th>
                      <th>Rejected</th>
                      <th>Absent</th>
                    </tr>
                  </thead>

                  <tbody>
                    {Object.entries(attendanceReport.section_breakdown || {}).map(
                      ([sectionName, sectionData]) => (
                        <tr key={sectionName}>
                          <td>{sectionName}</td>
                          <td>{sectionData.total_enrolled}</td>
                          <td>{sectionData.present}</td>
                          <td>{sectionData.rejected}</td>
                          <td>{sectionData.absent}</td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <aside className="side-column">
            <div className="panel">
              <h3>How QR Attendance Works</h3>

              <ol className="simple-list">
                <li>Teacher starts the QR attendance session.</li>
                <li>The QR code refreshes every 5 seconds.</li>
                <li>Student opens the website from phone.</li>
                <li>Student scans the QR code using camera.</li>
                <li>System asks for location permission.</li>
                <li>If the student is inside the allowed area, attendance is recorded as present.</li>
                <li>If the student is outside the allowed area, the record is rejected.</li>
              </ol>
            </div>
          </aside>
        </section>
      )}
      {activeTab === "materials" && (
        <section className="content-layout">
          <div className="main-column">
            {role === "teacher" && (
              <div className="panel">
                <h3>Add Material</h3>

                <form onSubmit={createMaterial}>
                  <input
                    placeholder="Material title"
                    value={newMaterial.title}
                    onChange={(e) =>
                      setNewMaterial({
                        ...newMaterial,
                        title: e.target.value,
                      })
                    }
                  />

                  <select
                    value={newMaterial.material_type}
                    onChange={(e) =>
                      setNewMaterial({
                        ...newMaterial,
                        material_type: e.target.value,
                      })
                    }
                  >
                    <option value="link">Link</option>
                    <option value="pdf">PDF</option>
                    <option value="sunum">Presentation</option>
                  </select>

                  <input
                    placeholder="https://example.com"
                    value={newMaterial.url}
                    onChange={(e) =>
                      setNewMaterial({
                        ...newMaterial,
                        url: e.target.value,
                      })
                    }
                  />

                  <textarea
                    placeholder="Description"
                    value={newMaterial.description}
                    onChange={(e) =>
                      setNewMaterial({
                        ...newMaterial,
                        description: e.target.value,
                      })
                    }
                  />

                  <button type="submit">Add Material</button>
                </form>
              </div>
            )}

            {materials.map((material) => (
              <div className="list-card" key={material.material_id}>
                <div>
                  <h3>{material.title}</h3>
                  <p>{material.description || "No description"}</p>
                  <p className="muted">{material.material_type}</p>
                </div>

                <a href={material.url} target="_blank" rel="noreferrer">
                  Open
                </a>
              </div>
            ))}

            {materials.length === 0 && (
              <div className="empty-state">No materials yet.</div>
            )}
          </div>
        </section>
      )}


      {activeTab === "officeHours" && (
        <section className="content-layout">
          <div className="main-column">
            <div className="panel">
              <h3>Office Hours</h3>
              <p className="muted">
                Students can request appointments from available teacher office hour slots.
              </p>
            </div>

            {role === "teacher" && (
              <>
                <div className="panel">
                  <h3>Create Office Hour Rule</h3>

                  <form onSubmit={createOfficeRule}>
                    <input
                      placeholder="Term name"
                      value={newOfficeRule.term_name}
                      onChange={(e) =>
                        setNewOfficeRule({
                          ...newOfficeRule,
                          term_name: e.target.value,
                        })
                      }
                    />

                    <div className="form-grid">
                      <div>
                        <label>Term Start Date</label>
                        <input
                          type="date"
                          value={newOfficeRule.term_start_date}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              term_start_date: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div>
                        <label>Term End Date</label>
                        <input
                          type="date"
                          value={newOfficeRule.term_end_date}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              term_end_date: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>

                    <div className="form-grid">
                      <div>
                        <label>Day</label>
                        <select
                          value={newOfficeRule.day_of_week}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              day_of_week: e.target.value,
                            })
                          }
                        >
                          <option value="Monday">Monday</option>
                          <option value="Tuesday">Tuesday</option>
                          <option value="Wednesday">Wednesday</option>
                          <option value="Thursday">Thursday</option>
                          <option value="Friday">Friday</option>
                        </select>
                      </div>

                      <div>
                        <label>Meeting Type</label>
                        <select
                          value={newOfficeRule.meeting_type}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              meeting_type: e.target.value,
                            })
                          }
                        >
                          <option value="offline">Offline</option>
                          <option value="online">Online</option>
                        </select>
                      </div>
                    </div>

                    <div className="form-grid">
                      <div>
                        <label>Start Time</label>
                        <input
                          type="time"
                          value={newOfficeRule.start_time}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              start_time: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div>
                        <label>End Time</label>
                        <input
                          type="time"
                          value={newOfficeRule.end_time}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              end_time: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>

                    <div className="form-grid">
                      <div>
                        <label>Slot Duration</label>
                        <input
                          type="number"
                          value={newOfficeRule.slot_duration_minutes}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              slot_duration_minutes: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div>
                        <label>Location</label>
                        <input
                          value={newOfficeRule.location}
                          onChange={(e) =>
                            setNewOfficeRule({
                              ...newOfficeRule,
                              location: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>

                    <button type="submit">Create Office Hours</button>
                  </form>
                </div>

                <div className="panel">
                  <h3>My Office Hour Rules</h3>

                  {officeRules.length === 0 && (
                    <p className="muted">No office hour rule found.</p>
                  )}

                  {officeRules.map((rule) => (
                    <div className="office-rule-card" key={rule.rule_id}>
                      <strong>{rule.day_of_week}</strong>
                      <span>{rule.start_time} - {rule.end_time}</span>
                      <span>{rule.location}</span>
                      <span>{rule.meeting_type}</span>
                    </div>
                  ))}
                </div>
              </>
            )}

            {role === "student" && (
              <>
                <div className="panel">
                  <h3>Find Available Slots</h3>

                  <div className="form-grid">
                    <div>
                      <label>Start Date</label>
                      <input
                        type="date"
                        value={slotRange.start_date}
                        onChange={(e) =>
                          setSlotRange({
                            ...slotRange,
                            start_date: e.target.value,
                          })
                        }
                      />
                    </div>

                    <div>
                      <label>End Date</label>
                      <input
                        type="date"
                        value={slotRange.end_date}
                        onChange={(e) =>
                          setSlotRange({
                            ...slotRange,
                            end_date: e.target.value,
                          })
                        }
                      />
                    </div>
                  </div>

                  <textarea
                    placeholder="Why do you want to meet the teacher?"
                    value={appointmentPurpose}
                    onChange={(e) => setAppointmentPurpose(e.target.value)}
                  />

                  <button onClick={loadAppointmentSlots}>Load Available Slots</button>
                </div>

                <div className="panel">
                  <h3>Available Appointment Slots</h3>

                  {appointmentSlots.length === 0 && (
                    <p className="muted">No slots loaded yet.</p>
                  )}

                  {appointmentSlots.map((slot) => {
                    const relatedAppointment = getStudentAppointmentForSlot(slot);
                    const isPending = relatedAppointment?.status === "pending";
                    const isApproved = relatedAppointment?.status === "approved";
                    const isRequesting = requestingSlotKey === getSlotKey(slot);

                    return (
                      <div className="slot-card" key={`${slot.rule_id}-${slot.start}`}>
                        <div>
                          <strong>{new Date(slot.start).toLocaleString()}</strong>
                          <p className="muted">
                            {slot.location} | {slot.meeting_type}
                          </p>

                          {isPending && (
                            <p className="muted">
                              Your request is waiting for teacher approval.
                            </p>
                          )}

                          {isApproved && (
                            <p className="muted">
                              Your appointment has been approved.
                            </p>
                          )}
                        </div>

                        {isPending ? (
                          <span className="pending-pill">Pending</span>
                        ) : isApproved ? (
                          <span className="approved-pill">Approved</span>
                        ) : slot.available ? (
                          <button
                            type="button"
                            disabled={isRequesting}
                            onClick={() => requestAppointment(slot)}
                          >
                            {isRequesting ? "Sending..." : "Request"}
                          </button>
                        ) : (
                          <span className="booked-pill">Booked</span>
                        )}
                      </div>
                    );
                  })}

                </div>
              </>
            )}
          </div>

          <aside className="side-column">
            {role === "teacher" && (
              <div className="panel">
                <h3>Appointment Requests</h3>

                {teacherAppointments.length === 0 && (
                  <p className="muted">No appointment request found.</p>
                )}

                {teacherAppointments.map((appointment) => (
                  <div className="appointment-card" key={appointment.appointment_id}>
                    <h4>{appointment.student_name}</h4>
                    <p>{appointment.purpose}</p>
                    <p className="muted">
                      {new Date(appointment.appointment_start).toLocaleString()}
                    </p>
                    <p>
                      Status:{" "}
                      <strong className={`status-text ${getAppointmentDisplayStatus(appointment)}`}>
                        {getAppointmentDisplayStatus(appointment)}
                      </strong>
                    </p>

                    {getAppointmentDisplayStatus(appointment) === "pending" && (
                      <div className="button-row">
                        <button
                          onClick={() =>
                            decideAppointment(appointment.appointment_id, "approve")
                          }
                        >
                          Approve
                        </button>

                        <button
                          className="secondary"
                          onClick={() =>
                            decideAppointment(appointment.appointment_id, "reject")
                          }
                        >
                          Reject
                        </button>
                      </div>
                    )}

                    {canCancelAppointment(appointment) && (
                      <button
                        className="danger-button"
                        onClick={() => cancelAppointment(appointment.appointment_id)}
                      >
                        Cancel Appointment
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}

            {role === "student" && (
              <div className="panel">
                <h3>My Appointments</h3>

                {studentAppointments.length === 0 && (
                  <p className="muted">No appointment request found.</p>
                )}

                {studentAppointments.map((appointment) => (
                  <div className="appointment-card" key={appointment.appointment_id}>
                    <h4>{appointment.teacher_name}</h4>
                    <p>{appointment.purpose}</p>
                    <p className="muted">
                      {new Date(appointment.appointment_start).toLocaleString()}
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
                    {canCancelAppointment(appointment) && (
                      <button
                        className="danger-button"
                        onClick={() => cancelAppointment(appointment.appointment_id)}
                      >
                        Cancel Appointment
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </aside>
        </section>
      )}

      {activeTab === "risk" && (
        <section className="panel">
          <h3>Academic Risk</h3>

          {role === "teacher" && riskReports && (
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Section</th>
                  <th>Attendance</th>
                  <th>Grade</th>
                  <th>Course Status</th>
                  <th>Course Academic Status</th>
                  <th>Course Recommendation</th>
                  <th>Overall Risk</th>
                  <th>Overall Academic Status</th>
                  <th>Overall Recommendation</th>
                </tr>
              </thead>

              <tbody>
                {riskReports.reports.map((report) => (
                  <tr key={report.student_id}>
                    <td>{report.student_name}</td>
                    <td>{report.section_name || "-"}</td>
                    <td>{report.attendance_percent}%</td>
                    <td>{report.avg_assignment_grade ?? "-"}</td>
                    <td>
                      <span className={`risk-pill ${report.course_risk_status}`}>
                        {report.course_risk_label || "Unknown"}
                      </span>
                    </td>

                    <td>{report.course_academic_status || "-"}</td>
                    <td>{report.course_recommendation || "-"}</td>

                    <td>
                      <span className={`risk-pill ${report.overall_model_prediction}`}>
                        {report.overall_model_prediction || "Unknown"}
                      </span>
                    </td>

                    <td>{report.overall_academic_status || "-"}</td>
                    <td>{report.overall_recommendation || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {role === "student" && studentReport && (
            <div>
              <div className="stats-grid">
                <div className="stat-card">
                  <span>Attendance</span>
                  <strong>
                    {studentReport.selected_course_metrics.attendance.attendance_percent}%
                  </strong>
                </div>

                <div className="stat-card">
                  <span>Average Grade</span>
                  <strong>
                    {studentReport.selected_course_metrics.avg_assignment_grade ?? "-"}
                  </strong>
                </div>

                <div className="stat-card">
                  <span>Status</span>
                  <strong>{studentReport.academic_status}</strong>
                </div>

                <div className="stat-card">
                  <span>Course Status</span>
                  <strong>
                    <span className={`risk-pill ${studentReport.course_risk_status}`}>
                      {studentReport.course_risk_label || "Unknown"}
                    </span>
                  </strong>
                </div>

                <div className="stat-card">
                  <span>Overall Risk</span>
                  <strong>
                    <span className={`risk-pill ${studentReport.overall_model_prediction}`}>
                      {studentReport.overall_model_prediction || "Unknown"}
                    </span>
                  </strong>
                </div>
              </div>

              <div className="report-box">
                <h4>Interpretation</h4>
                <p>{studentReport.interpretation}</p>

                <h4>Recommendation</h4>
                <p>{studentReport.recommendation}</p>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export default CoursePage;
