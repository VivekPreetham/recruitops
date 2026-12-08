import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { isLoggedIn } from "./api";
import ApplicationPage from "./pages/Application";
import CandidateApplication from "./pages/CandidateApplication";
import CandidateJob from "./pages/CandidateJob";
import Compare from "./pages/Compare";
import JobDetail from "./pages/JobDetail";
import JobNew from "./pages/JobNew";
import Jobs from "./pages/Jobs";
import Login from "./pages/Login";
import Portal from "./pages/Portal";
import Rankings from "./pages/Rankings";
import RecruiterInterview from "./pages/RecruiterInterview";
import Register from "./pages/Register";
import RegisterCandidate from "./pages/RegisterCandidate";

function Guard({ children }: { children: ReactNode }) {
  if (!isLoggedIn()) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/register/candidate" element={<RegisterCandidate />} />
      <Route
        path="/portal"
        element={
          <Guard>
            <Portal />
          </Guard>
        }
      />
      <Route
        path="/portal/jobs/:id"
        element={
          <Guard>
            <CandidateJob />
          </Guard>
        }
      />
      <Route
        path="/portal/applications/:appId"
        element={
          <Guard>
            <CandidateApplication />
          </Guard>
        }
      />
      <Route
        path="/jobs"
        element={
          <Guard>
            <Jobs />
          </Guard>
        }
      />
      <Route
        path="/jobs/new"
        element={
          <Guard>
            <JobNew />
          </Guard>
        }
      />
      <Route
        path="/jobs/:id"
        element={
          <Guard>
            <JobDetail />
          </Guard>
        }
      />
      <Route
        path="/jobs/:id/rankings"
        element={
          <Guard>
            <Rankings />
          </Guard>
        }
      />
      <Route
        path="/jobs/:id/compare"
        element={
          <Guard>
            <Compare />
          </Guard>
        }
      />
      <Route
        path="/applications/:appId"
        element={
          <Guard>
            <ApplicationPage />
          </Guard>
        }
      />
      <Route
        path="/applications/:appId/interview"
        element={
          <Guard>
            <RecruiterInterview />
          </Guard>
        }
      />
      <Route path="*" element={<Navigate to={isLoggedIn() ? "/jobs" : "/login"} replace />} />
    </Routes>
  );
}
