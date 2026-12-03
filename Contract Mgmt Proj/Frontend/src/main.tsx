import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import AtRisk from "./pages/AtRisk";
import AwaitingAction from "./pages/AwaitingAction";
import ContractDetail from "./pages/ContractDetail";
import { Contracts, Workflows } from "./pages/Contracts";
import DueSoon from "./pages/DueSoon";
import Home from "./pages/Home";
import Login from "./pages/Login";
import NewRequest from "./pages/NewRequest";
import WorkflowDetail from "./pages/WorkflowDetail";
import "./styles.css";

function Protected() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  return user ? <Layout /> : <Navigate to="/login" replace />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Protected />}>
            <Route path="/" element={<Home />} />
            <Route path="/due-soon" element={<DueSoon />} />
            <Route path="/awaiting-action" element={<AwaitingAction />} />
            <Route path="/at-risk" element={<AtRisk />} />
            <Route path="/contracts" element={<Contracts />} />
            <Route path="/contracts/:id" element={<ContractDetail />} />
            <Route path="/workflows" element={<Workflows />} />
            <Route path="/workflows/:id" element={<WorkflowDetail />} />
            <Route path="/new-request" element={<NewRequest />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </React.StrictMode>,
);
