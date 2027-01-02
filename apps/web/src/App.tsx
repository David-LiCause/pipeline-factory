// Routes. The main page lists everything; each pipeline has its own page.

import { Navigate, Route, Routes } from "react-router"

import { AppLayout } from "@/components/layout/AppLayout"
import HomePage from "@/pages/home/HomePage"
import PipelinesPage from "@/pages/pipelines/PipelinesPage"

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        {/* The list is a section of the main page. Breadcrumbs use this path. */}
        <Route path="pipelines" element={<Navigate to="/#pipelines" replace />} />
        <Route path="pipelines/:name" element={<PipelinesPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
