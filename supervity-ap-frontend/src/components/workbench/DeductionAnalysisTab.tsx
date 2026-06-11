// src/components/workbench/DeductionAnalysisTab.tsx
"use client";

import { useState, useEffect } from "react";
import { getDeductionAnalysis, type DeductionAnalysisResponse } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Loader2, AlertCircle, FileCheck2, MinusCircle } from "lucide-react";

interface DeductionAnalysisTabProps {
  invoiceDbId: number;
}

const DetailItem = ({ label, value, isCurrency = false }: { label: string; value: React.ReactNode; isCurrency?: boolean }) => (
  <div>
    <p className="text-sm font-medium text-gray-500">{label}</p>
    <p className="text-lg font-semibold text-gray-900">
      {isCurrency && typeof value === 'number' ? `₹${value.toFixed(2)}` : value || "N/A"}
    </p>
  </div>
);

export const DeductionAnalysisTab = ({ invoiceDbId }: DeductionAnalysisTabProps) => {
  const [analysis, setAnalysis] = useState<DeductionAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    getDeductionAnalysis(invoiceDbId)
      .then(setAnalysis)
      .catch(err => setError(err.message || "Failed to load analysis data."))
      .finally(() => setIsLoading(false));
  }, [invoiceDbId]);

  if (isLoading) {
    return (
      <div className="flex justify-center items-center h-full p-8">
        <Loader2 className="w-8 h-8 animate-spin text-purple-accent" />
        <p className="ml-4 text-lg">Running final analysis...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8 text-center text-red-600">
        <AlertCircle className="w-12 h-12 mx-auto mb-2" />
        <h3 className="text-xl font-bold">Could not load analysis</h3>
        <p>{error}</p>
      </div>
    );
  }

  if (!analysis) return null;

  const { process_summary, deduction_calculation } = analysis;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Process Summary</CardTitle>
          <CardDescription>Final overview of the fully processed invoice.</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <DetailItem label="Invoice #" value={process_summary.invoice_number} />
          <DetailItem label="Vendor" value={process_summary.vendor_name} />
          <DetailItem label="Status" value={process_summary.status} />
          <DetailItem label="Original Invoice Value" value={process_summary.invoice_value} isCurrency />
        </CardContent>
      </Card>

      <Card className="border-l-4 border-purple-accent">
         <CardHeader>
          <CardTitle>Final Payment Calculation</CardTitle>
        </CardHeader>
        <CardContent>
            {deduction_calculation ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-6">
                    {/* Left side: Amounts */}
                    <div className="space-y-4">
                        <DetailItem label="Original Invoice Value" value={process_summary.invoice_value} isCurrency />
                        <div className="flex items-center">
                            <MinusCircle className="text-red-500 w-5 h-5 mr-2"/>
                            <DetailItem label="Quality Deduction" value={deduction_calculation.deduction_amount} isCurrency />
                        </div>
                        <div className="border-t pt-4">
                            <DetailItem label="Final Payable Amount" value={process_summary.final_payable_amount} isCurrency />
                        </div>
                    </div>

                    {/* Right side: Reasoning */}
                    <div className="p-4 bg-gray-50 rounded-lg border">
                        <h4 className="font-semibold text-gray-800">Reasoning</h4>
                        <p className="text-sm text-gray-600 mt-2 italic">
                            "{deduction_calculation.reasoning}"
                        </p>

                        <h4 className="font-semibold text-gray-800 mt-4 pt-4 border-t">Calculation Details</h4>
                        <dl className="mt-2 text-xs space-y-1">
                            <div className="flex justify-between"><dt>Guaranteed GCV:</dt><dd className="font-mono">{deduction_calculation.calculation_details.guaranteed_gcv} Kcal/Kg</dd></div>
                            <div className="flex justify-between"><dt>Actual GCV:</dt><dd className="font-mono">{deduction_calculation.calculation_details.actual_gcv} Kcal/Kg</dd></div>
                            <div className="flex justify-between"><dt>Penalty Threshold:</dt><dd className="font-mono">{deduction_calculation.calculation_details.penalty_threshold_gcv} Kcal/Kg</dd></div>
                            <div className="flex justify-between"><dt>Penalty Rate:</dt><dd className="font-mono">₹{deduction_calculation.calculation_details.penalty_rate?.toFixed(2)} / CV</dd></div>
                        </dl>
                    </div>
                </div>
            ) : (
                 <div className="flex items-center gap-3 text-gray-600">
                    <FileCheck2 className="w-8 h-8 text-green-600"/>
                    <div>
                        <p className="font-semibold">No deduction analysis was performed.</p>
                        <p className="text-sm">This typically means the invoice did not meet the criteria for a quality-based deduction calculation.</p>
                    </div>
                 </div>
            )}
        </CardContent>
      </Card>
    </div>
  );
}; 