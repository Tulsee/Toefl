import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Button, ErrorState, FullPageSpinner } from "./components/ui";
import { useBootstrap } from "./lib/hooks";
import { Dashboard } from "./pages/Dashboard";
import { History } from "./pages/History";
import { Learn, Lesson } from "./pages/Learn";
import { Mistakes } from "./pages/Mistakes";
import { Practice } from "./pages/Practice";
import { Resources } from "./pages/Resources";
import { Review } from "./pages/Review";
import { SessionPlayer } from "./pages/SessionPlayer";
import { Settings } from "./pages/Settings";
import { Tests } from "./pages/Tests";
import { GrammarRules, GrammarTopicPage } from "./pages/GrammarRules";
import { PracticeDrills, VocabularyGrammar } from "./pages/VocabularyGrammar";
import { WordList } from "./pages/WordList";
import { Welcome } from "./pages/Welcome";

export function App() {
  const boot = useBootstrap();
  const location = useLocation();

  if (boot.isLoading) return <FullPageSpinner />;
  if (boot.isError || !boot.data)
    return (
      <ErrorState
        title="Bandwise can't reach its local service"
        message="Make sure the app was started with start.bat, then reload this page."
        action={<Button onClick={() => window.location.reload()}>Reload</Button>}
      />
    );

  if (!boot.data.settings.onboarded && location.pathname !== "/welcome") return <Navigate to="/welcome" replace />;

  return (
    <Routes>
      <Route path="/welcome" element={<Welcome />} />
      <Route path="/session/:sid" element={<SessionPlayer />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="practice" element={<Practice />} />
        <Route path="vocabulary-grammar" element={<VocabularyGrammar />}>
          <Route index element={<WordList />} />
          <Route path="grammar" element={<GrammarRules />} />
          <Route path="grammar/:topicId" element={<GrammarTopicPage />} />
          <Route path="practice" element={<PracticeDrills />} />
        </Route>
        <Route path="learn" element={<Learn />} />
        <Route path="learn/:slug" element={<Lesson />} />
        <Route path="learn/resources" element={<Resources />} />
        <Route path="tests" element={<Tests />} />
        <Route path="history" element={<History />} />
        <Route path="mistakes" element={<Mistakes />} />
        <Route path="review/:sid" element={<Review />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
