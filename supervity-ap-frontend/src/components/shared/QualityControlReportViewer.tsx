// src/components/shared/QualityControlReportViewer.tsx
"use client";

import * as React from "react";
import { DocumentViewer } from "@/components/shared/DocumentViewer";
import { Card } from "@/components/ui/Card";
import { type QualityControlReport } from "@/lib/api";
import { format, parseISO } from "date-fns";
import { X } from "lucide-react";

interface QualityControlReportViewerProps {
  report: QualityControlReport;
  onClose: () => void;
}

type AnalysisData = Record<string, string | number | null>;

export const QualityControlReportViewer = ({ report, onClose }: QualityControlReportViewerProps) => {
  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
      <div className="bg-white rounded-lg w-full max-w-7xl h-[90vh] flex flex-col">
        {/* Header */}
        <div className="p-4 border-b flex justify-between items-center bg-gray-50">
          <h2 className="text-lg font-semibold text-gray-900">Quality Control Report Details</h2>
          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-700 p-2 hover:bg-gray-100 rounded-full transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 flex gap-6 p-6 min-h-0 overflow-hidden">
          {/* Left side - PDF Viewer */}
          <div className="flex-1 border rounded-lg overflow-hidden bg-gray-100">
            <DocumentViewer filePath={report.file_path || null} />
          </div>

          {/* Right side - Report Details */}
          <div className="w-96 space-y-4 overflow-y-auto pr-2">
            <Card className="shadow-sm">
              <div className="p-4">
                <h3 className="font-semibold mb-4 text-gray-900">Report Information</h3>
                
                <div className="mb-3">
                  <label className="text-sm text-gray-500 block mb-1">RR Number</label>
                  <p className="font-medium text-gray-900">{report.rr_number}</p>
                </div>

                <div className="mb-3">
                  <label className="text-sm text-gray-500 block mb-1">Created At</label>
                  <p className="font-medium text-gray-900">
                    {format(parseISO(report.created_at), 'PPP')}
                  </p>
                </div>

                {report.actual_gcv !== null && (
                  <div className="mb-3">
                    <label className="text-sm text-gray-500 block mb-1">Actual GCV</label>
                    <p className="font-medium text-gray-900 font-mono">
                      {report.actual_gcv.toLocaleString()}
                    </p>
                  </div>
                )}
              </div>
            </Card>

            {report.analysis_data && Object.keys(report.analysis_data).length > 0 && (
              <Card className="shadow-sm">
                <div className="p-4">
                  <h3 className="font-semibold mb-4 text-gray-900">Analysis Results</h3>
                  {Object.entries(report.analysis_data as AnalysisData).map(([key, value]) => {
                    if (value !== null && value !== undefined && value !== '') {
                      return (
                        <div key={key} className="mb-3">
                          <label className="text-sm text-gray-500 block mb-1">{key}</label>
                          <p className="font-medium text-gray-900 font-mono">
                            {typeof value === 'number' ? value.toFixed(2) : value}
                          </p>
                        </div>
                      );
                    }
                    return null;
                  })}
                </div>
              </Card>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}; 