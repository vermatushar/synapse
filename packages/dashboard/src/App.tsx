import { Routes, Route } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Overview } from "./views/Overview";
import { Runs } from "./views/Runs";
import { RunDetail } from "./views/RunDetail";
import { Signals } from "./views/Signals";
import { Search } from "./views/Search";
import { Experiments } from "./views/Experiments";
import { ExperimentDetail } from "./views/ExperimentDetail";
import { Alerts } from "./views/Alerts";
import { Jobs } from "./views/Jobs";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="runs" element={<Runs />} />
        <Route path="runs/:runId" element={<RunDetail />} />
        <Route path="signals" element={<Signals />} />
        <Route path="search" element={<Search />} />
        <Route path="experiments" element={<Experiments />} />
        <Route path="experiments/:experimentId" element={<ExperimentDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="jobs" element={<Jobs />} />
      </Route>
    </Routes>
  );
}
