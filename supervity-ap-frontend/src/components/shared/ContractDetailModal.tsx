// src/components/shared/ContractDetailModal.tsx
"use client";

import { type Contract } from "@/lib/api";
import { Modal } from "@/components/ui/Modal";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/Table";

interface ContractDetailModalProps {
  isOpen: boolean;
  onClose: () => void;
  contract: Contract | null;
}

// Helper component for displaying key-value pairs
const DetailItem = ({ label, value }: { label: string; value: React.ReactNode }) => (
  <div>
    <p className="text-sm font-medium text-gray-500">{label}</p>
    <p className="text-md text-gray-900">{value || "N/A"}</p>
  </div>
);

// Helper to render the structured terms
const StructuredTermsViewer = ({ terms }: { terms: Contract['structured_terms'] }) => {
  if (!terms) return <p className="text-sm text-gray-500">No structured terms were extracted.</p>;

  const priceSchedule = (terms.price_schedule as any[]) || [];
  const penaltyClauses = terms.penalty_clauses as Record<string, any> || {};

  return (
    <div className="space-y-6">
      {/* Price Schedule Section */}
      {priceSchedule.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Price Schedule</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Item</TableHead>
                  <TableHead className="text-right">Value</TableHead>
                  <TableHead>Unit</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {priceSchedule.map((item, index) => (
                  <TableRow key={index}>
                    <TableCell className="font-medium">{item.item}</TableCell>
                    <TableCell className="text-right font-mono">{item.value}</TableCell>
                    <TableCell>{item.unit}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Penalty Clauses Section */}
      {Object.keys(penaltyClauses).length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Quality Penalty Clauses</CardTitle></CardHeader>
          <CardContent>
            <div className="space-y-4">
              {Object.entries(penaltyClauses).map(([metric, clause]) => (
                <div key={metric} className="p-3 border rounded-md">
                  <h4 className="font-semibold text-purple-accent">{metric}</h4>
                  <dl className="mt-1 text-xs grid grid-cols-2 gap-x-4 gap-y-1">
                    <DetailItem label="Requirement" value={clause.requirement} />
                    <DetailItem label="Penalty Rate" value={clause.penalty_rate} />
                    <DetailItem label="Penalty Range" value={clause.penalty_range} />
                    <DetailItem label="Rejection Threshold" value={clause.rejection_threshold} />
                  </dl>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export const ContractDetailModal = ({ isOpen, onClose, contract }: ContractDetailModalProps) => {
  if (!isOpen || !contract) return null;

  const buyer = (contract.parties as any[])?.find(p => p.role === 'Buyer')?.name || 'N/A';
  const seller = (contract.parties as any[])?.find(p => p.role === 'Seller')?.name || 'N/A';

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Contract Details: ${contract.contract_id}`}>
      <div className="space-y-4 max-h-[80vh] overflow-y-auto p-1">
        
        {/* Summary Card */}
        <Card className="bg-gray-50">
          <CardHeader>
            <CardTitle className="text-lg">AI Summary</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-gray-700 italic">
              {contract.summary || "No AI summary was generated for this contract."}
            </p>
          </CardContent>
        </Card>
        
        {/* Key Info Section */}
        <div className="grid grid-cols-2 gap-4">
          <DetailItem label="Buyer" value={buyer} />
          <DetailItem label="Seller" value={seller} />
          <DetailItem label="Effective Date" value={contract.effective_date} />
          <DetailItem label="End Date" value={contract.end_date} />
        </div>
        <DetailItem label="Subject" value={contract.subject} />
        
        {/* Structured Terms Viewer */}
        <StructuredTermsViewer terms={contract.structured_terms} />
      </div>
    </Modal>
  );
}; 