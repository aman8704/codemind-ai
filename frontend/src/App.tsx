import { Route, Routes } from "react-router";

import { FEATURES } from "./components/features";
import { Layout } from "./components/Layout";
import { Chat } from "./pages/Chat";
import { Dashboard } from "./pages/Dashboard";
import { Documentation } from "./pages/Documentation";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { Picker } from "./pages/Picker";
import { Repositories } from "./pages/Repositories";
import { Review } from "./pages/Review";
import { Settings } from "./pages/Settings";
import { Tests } from "./pages/Tests";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="dashboard" element={<Repositories />} />
        {FEATURES.map((f) => (
          <Route
            key={f.path}
            path={f.path}
            element={<Picker key={f.path} feature={f.path} title={f.label} />}
          />
        ))}
        <Route path="repositories/:repositoryId">
          <Route index element={<Dashboard />} />
          <Route path="chat" element={<Chat />} />
          <Route path="review" element={<Review />} />
          <Route path="documentation" element={<Documentation />} />
          <Route path="tests" element={<Tests />} />
        </Route>
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
