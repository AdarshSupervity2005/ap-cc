"use client";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { AutomationRulesManager } from "@/components/settings/AutomationRulesManager";
import { VendorSettingsTable } from "@/components/shared/VendorSettingsTable";
import { ConfigureExtractionTab } from "@/components/settings/ConfigureExtractionTab";
// --- NEW IMPORTS ---
import { UserManagement } from "@/components/settings/UserManagement";
import { SlaManager } from "@/components/settings/SlaManager";
import { useAppContext } from "@/lib/AppContext";
import { cn } from "@/lib/utils";
// --- END IMPORTS ---

export default function AiPoliciesPage() {
  // --- NEW LOGIC ---
  const { currentUser } = useAppContext();
  const isAdmin = currentUser?.role.name === 'admin';
  const gridColsClass = isAdmin ? "grid-cols-5" : "grid-cols-4";
  // --- END NEW LOGIC ---

  // --- PREVENT NON-ADMIN ACCESS ---
  if (!isAdmin) {
    return (
      <div className="p-8 text-center">
        <h1 className="text-xl font-bold">Access Denied</h1>
        <p className="text-gray-600">You do not have permission to view AI Policies.</p>
      </div>
    );
  }
  // --- END ACCESS CONTROL ---

  return (
    <div className="space-y-6">
      <Tabs defaultValue="rules" className="w-full">
        {/* --- MODIFIED TABS LIST --- */}
        <TabsList className={cn("grid w-full", gridColsClass)}>
          <TabsTrigger value="rules">Automation Rules</TabsTrigger>
          <TabsTrigger value="slas">SLA Policies</TabsTrigger>
          <TabsTrigger value="vendors">Vendor Policies</TabsTrigger>
          <TabsTrigger value="extraction">Extraction Fields</TabsTrigger>
          {isAdmin && <TabsTrigger value="users">User Management</TabsTrigger>}
        </TabsList>

        <TabsContent value="rules">
          <Card>
            <CardHeader>
              <CardTitle>Automation Rules</CardTitle>
              <CardDescription>
                Create explicit rules to automatically process invoices. These rules are always followed and take precedence over learned patterns.
              </CardDescription>
            </CardHeader>
            <CardContent>
                <AutomationRulesManager />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="slas">
          <Card>
            <CardHeader>
              <CardTitle>SLA Policies</CardTitle>
              <CardDescription>
                Define Service Level Agreements to monitor invoice processing times and get alerted to potential bottlenecks.
              </CardDescription>
            </CardHeader>
            <CardContent>
                <SlaManager />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="vendors">
            <VendorSettingsTable />
        </TabsContent>

        <TabsContent value="extraction">
            <ConfigureExtractionTab />
        </TabsContent>

        {/* --- ADD NEW TABS CONTENT --- */}
        {isAdmin && (
          <TabsContent value="users">
            <Card>
              <CardHeader>
                <CardTitle>User Management</CardTitle>
                <CardDescription>Approve new users and assign vendors to AP Processors.</CardDescription>
              </CardHeader>
              <CardContent>
                <UserManagement />
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
} 