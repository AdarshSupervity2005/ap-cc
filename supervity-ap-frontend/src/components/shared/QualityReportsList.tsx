// src/components/shared/QualityReportsList.tsx
"use client";

import { useState, useEffect, useMemo } from "react";
import { getQualityReports, type QualityControlReport } from "@/lib/api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/Table";
import { format, parseISO } from "date-fns";
import toast from "react-hot-toast";
import { Loader2, ServerCrash, FlaskConical } from "lucide-react";
import { EmptyState } from "./EmptyState";
import { QualityControlReportViewer } from "./QualityControlReportViewer";
import { Button } from "@/components/ui/Button";

export const QualityReportsList = () => {
  const [reports, setReports] = useState<QualityControlReport[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedReport, setSelectedReport] = useState<QualityControlReport | null>(null);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    getQualityReports()
      .then(setReports)
      .catch((err) => {
        setError(err.message || "Failed to load QC reports.");
        toast.error("Could not fetch QC reports.");
      })
      .finally(() => setIsLoading(false));
  }, []);

  // Dynamically determine table headers from the analysis_data of all reports
  const dynamicHeaders = useMemo(() => {
    const allKeys = new Set<string>();
    reports.forEach(report => {
      if (report.analysis_data) {
        Object.keys(report.analysis_data).forEach(key => allKeys.add(key));
      }
    });
    return Array.from(allKeys).sort(); // Sort for consistent column order
  }, [reports]);

  if (isLoading) {
    return (
      <div className="flex justify-center items-center h-48">
        <Loader2 className="w-8 h-8 animate-spin text-gray-500" />
      </div>
    );
  }

  if (error) {
    return (
      <EmptyState
        Icon={ServerCrash}
        title="Error Loading Reports"
        description={error}
        className="py-16"
      />
    );
  }

  if (reports.length === 0) {
    return (
      <EmptyState
        Icon={FlaskConical}
        title="No Quality Control Reports Found"
        description="Ingest QC reports (PDF or CSV) via the Data Center to see them here."
        className="py-16"
      />
    );
  }

  return (
    <>
      <div className="border rounded-lg overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>RR Number</TableHead>
              <TableHead>Created At</TableHead>
              <TableHead className="text-right">Actual GCV</TableHead>
              {/* Render dynamic headers for analysis data */}
              {dynamicHeaders.map(header => (
                <TableHead key={header} className="text-right">{header}</TableHead>
              ))}
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {reports.map((report) => (
              <TableRow key={report.id}>
                <TableCell className="font-medium">{report.rr_number || 'N/A'}</TableCell>
                <TableCell>
                  {report.created_at ? format(parseISO(report.created_at), 'MMM d, yyyy') : 'N/A'}
                </TableCell>
                <TableCell className="text-right font-mono">
                  {report.actual_gcv ? report.actual_gcv.toLocaleString() : '–'}
                </TableCell>
                {/* Render dynamic data cells */}
                {dynamicHeaders.map(header => {
                  const value = report.analysis_data ? (report.analysis_data as Record<string, any>)[header] : undefined;
                  return (
                    <TableCell key={header} className="text-right font-mono">
                      {typeof value === 'number' ? value.toFixed(2) : (value || '–')}
                    </TableCell>
                  );
                })}
                <TableCell className="text-right">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setSelectedReport(report)}
                  >
                    View
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>

      {/* Report Viewer Modal */}
      {selectedReport && (
        <QualityControlReportViewer
          report={selectedReport}
          onClose={() => setSelectedReport(null)}
        />
      )}
    </>
  );
}; 