
import React from 'react';

import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Outlet
} from 'react-router-dom';

import DashboardPage from './pages/DashboardPage';
import IngestPage from './pages/IngestPage';
import SummariesPage from './pages/SummariesPage';
import ChatVideoPage from './pages/ChatVideoPage';
import SummaryNotesPage from './pages/SummaryNotesPage';
import FlashcardsQuizPage from './pages/FlashcardsQuizPage';
import HistorySavedPage from './pages/HistorySavedPage';
import SettingsPage from './pages/SettingsPage';
import ExportReportPage from './pages/ExportReportPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';


// --------------------------------------------------
// PROTECTED ROUTES
// --------------------------------------------------

const ProtectedRoute = () => {

  const isAuthenticated =
    localStorage.getItem('isAuthenticated') === 'true';

  return isAuthenticated
    ? <Outlet />
    : <Navigate to="/login" replace />;

};


// --------------------------------------------------
// PUBLIC ROUTES
// --------------------------------------------------

const PublicRoute = () => {

  const isAuthenticated =
    localStorage.getItem('isAuthenticated') === 'true';

  return isAuthenticated
    ? <Navigate to="/" replace />
    : <Outlet />;

};


// --------------------------------------------------
// APP ROUTER
// --------------------------------------------------

export function App() {

  return (

    <BrowserRouter>

      <Routes>


        {/* PUBLIC ROUTES */}

        <Route element={<PublicRoute />}>

          <Route
            path="/login"
            element={<LoginPage />}
          />

          <Route
            path="/register"
            element={<RegisterPage />}
          />

        </Route>


        {/* PROTECTED ROUTES */}

        <Route element={<ProtectedRoute />}>

          <Route
            path="/"
            element={<DashboardPage />}
          />

          <Route
            path="/media"
            element={<DashboardPage />}
          />


          {/* INGEST */}

          <Route
            path="/ingest"
            element={<IngestPage />}
          />


          {/* CHAT AND VIDEO */}

          <Route
            path="/chat"
            element={<ChatVideoPage />}
          />


          {/* SUMMARIES */}

          <Route
            path="/summaries"
            element={<SummariesPage />}
          />


          {/* NOTES AND CHAPTERS */}

          <Route
            path="/notes"
            element={<SummaryNotesPage />}
          />

          <Route
            path="/summary"
            element={<SummaryNotesPage />}
          />


          {/* FLASHCARDS AND QUIZ */}

          <Route
            path="/quiz"
            element={<FlashcardsQuizPage />}
          />

          <Route
            path="/flashcards"
            element={<FlashcardsQuizPage />}
          />


          {/* HISTORY */}

          <Route
            path="/history"
            element={<HistorySavedPage />}
          />

          <Route
            path="/saved"
            element={<HistorySavedPage />}
          />


          {/* SETTINGS */}

          <Route
            path="/settings"
            element={<SettingsPage />}
          />


          {/* EXPORT */}

          <Route
            path="/export"
            element={<ExportReportPage />}
          />

        </Route>


        {/* FALLBACK */}

        <Route
          path="*"
          element={<Navigate to="/login" replace />}
        />

      </Routes>

    </BrowserRouter>

  );

}


export default App;
