// src/app/contracts/page.tsx
"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { ContractsList } from "@/components/shared/ContractsList"; // We will create this component next

export default function ContractsPage() {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Contract Hub</CardTitle>
          <CardDescription>
            Browse and review all ingested legal agreements and contracts.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ContractsList />
        </CardContent>
      </Card>
    </div>
  );
} 