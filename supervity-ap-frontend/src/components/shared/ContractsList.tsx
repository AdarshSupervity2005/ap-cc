// src/components/shared/ContractsList.tsx
"use client";

import { useState, useEffect } from "react";
import { getContracts, type Contract } from "@/lib/api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { format, parseISO } from "date-fns";
import toast from "react-hot-toast";
import { Loader2, Eye, FileText, ServerCrash } from "lucide-react";
import { EmptyState } from "./EmptyState";
import { ContractDetailModal } from './ContractDetailModal';

export const ContractsList = () => {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedContract, setSelectedContract] = useState<Contract | null>(null);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    getContracts()
      .then(setContracts)
      .catch((err) => {
        setError(err.message || "Failed to load contracts.");
        toast.error("Could not fetch contracts.");
      })
      .finally(() => setIsLoading(false));
  }, []);

  const getStatus = (contract: Contract): { text: string; variant: "success" | "warning" | "default" } => {
    if (!contract.end_date) return { text: "Ongoing", variant: "success" };
    
    const endDate = parseISO(contract.end_date);
    const now = new Date();
    
    if (endDate < now) {
      return { text: "Expired", variant: "default" };
    }
    if (endDate.getTime() - now.getTime() < 30 * 24 * 60 * 60 * 1000) { // Less than 30 days remaining
      return { text: "Expires Soon", variant: "warning" };
    }
    return { text: "Active", variant: "success" };
  };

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
        title="Error Loading Contracts"
        description={error}
        className="py-16"
      />
    );
  }

  if (contracts.length === 0) {
    return (
      <EmptyState
        Icon={FileText}
        title="No Contracts Found"
        description="Ingest contract documents via the Data Center to see them here."
        className="py-16"
      />
    );
  }

  return (
    <>
      <div className="border rounded-lg overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Contract ID</TableHead>
              <TableHead>Subject</TableHead>
              <TableHead>Parties</TableHead>
              <TableHead>Effective Date</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Action</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {contracts.map((contract) => {
              const status = getStatus(contract);
              const buyer = (contract.parties as any[])?.find(p => p.role === 'Buyer')?.name || 'N/A';
              const seller = (contract.parties as any[])?.find(p => p.role === 'Seller')?.name || 'N/A';

              return (
                <TableRow key={contract.id}>
                  <TableCell className="font-mono text-xs">{contract.contract_id}</TableCell>
                  <TableCell className="font-medium max-w-xs truncate">{contract.subject}</TableCell>
                  <TableCell className="text-sm">
                    <div className="flex flex-col">
                      <span className="font-semibold">{seller}</span>
                      <span className="text-gray-500 text-xs">to {buyer}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    {contract.effective_date ? format(parseISO(contract.effective_date), 'MMM d, yyyy') : 'N/A'}
                  </TableCell>
                  <TableCell>
                    <Badge variant={status.variant}>{status.text}</Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <Button variant="ghost" size="sm" onClick={() => setSelectedContract(contract)}>
                      <Eye className="h-4 w-4" />
                    </Button>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      <ContractDetailModal 
        isOpen={!!selectedContract}
        onClose={() => setSelectedContract(null)}
        contract={selectedContract}
      />
    </>
  );
}; 