import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { AppProvider } from './contexts/AppContext';
import { Navbar } from './components/Navbar';
import { Footer } from './components/Footer';
import { ShieldBot } from './components/ShieldBot';
import { ScrollManager } from './components/ScrollManager';
import { HomePage } from './pages/HomePage';

const ScanCentrePage = lazy(() =>
  import('./pages/ScanCentrePage').then((m) => ({ default: m.ScanCentrePage })),
);
const LearnPage = lazy(() =>
  import('./pages/LearnPage').then((m) => ({ default: m.LearnPage })),
);
const SimulatorPage = lazy(() =>
  import('./pages/SimulatorPage').then((m) => ({ default: m.SimulatorPage })),
);
const QuizPage = lazy(() =>
  import('./pages/QuizPage').then((m) => ({ default: m.QuizPage })),
);
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })),
);
const EmergencyPage = lazy(() =>
  import('./pages/EmergencyPage').then((m) => ({ default: m.EmergencyPage })),
);
const AboutPage = lazy(() =>
  import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })),
);
const VerifyCertificatePage = lazy(() =>
  import('./pages/VerifyCertificatePage').then((m) => ({ default: m.VerifyCertificatePage })),
);

const RouteFallback: React.FC = () => (
  <div className="mx-auto flex min-h-[50vh] max-w-5xl flex-col items-center justify-center gap-3 px-4 py-16" role="status" aria-live="polite">
    <div className="h-8 w-8 animate-spin rounded-full border-2 border-cs-border border-t-cs-cyan" />
    <span className="sr-only">Loading page…</span>
  </div>
);

export function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AppProvider>
        <BrowserRouter>
          <ScrollManager />
          <div className="flex min-h-screen flex-col bg-cs-bg text-cs-text">
            <Navbar />
            <main className="flex-1">
              <Suspense fallback={<RouteFallback />}>
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/scan" element={<ScanCentrePage />} />
                  <Route path="/learn" element={<LearnPage />} />
                  <Route path="/simulator" element={<SimulatorPage />} />
                  <Route path="/quiz" element={<QuizPage />} />
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/emergency" element={<EmergencyPage />} />
                  <Route path="/about" element={<AboutPage />} />
                  <Route path="/verify" element={<VerifyCertificatePage />} />
                  <Route path="/verify/:certificateId" element={<VerifyCertificatePage />} />
                  <Route path="*" element={<HomePage />} />
                </Routes>
              </Suspense>
            </main>
            <Footer />
            <ShieldBot />
          </div>
        </BrowserRouter>
      </AppProvider>
    </MotionConfig>
  );
}

export default App;
