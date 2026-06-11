// src/app/quality-control/page.tsx
"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { QualityReportsList } from "@/components/shared/QualityReportsList";

export default function QualityControlPage() {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Quality Control Hub</CardTitle>
          <CardDescription>
            Review and analyze all ingested quality control and material analysis reports.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <QualityReportsList />
        </CardContent>
      </Card>
    </div>
  );
} 