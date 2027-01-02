// Routes. The main page lists everything; each record has its own page, in src/pages/<type>/.

import { Navigate, Route, Routes } from "react-router"

import { AppLayout } from "@/components/layout/AppLayout"
import HomePage from "@/pages/home/HomePage"
import WorkflowsPage from "@/pages/workflows/WorkflowsPage"

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        {/* The list is a section of the main page. Breadcrumbs use this path. */}
        <Route path="workflows" element={<Navigate to="/#workflows" replace />} />
        <Route path="workflows/:workflowId" element={<WorkflowsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
