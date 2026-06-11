"use client";
import { useEffect, useState, FormEvent, useCallback } from "react";
import { 
    getLearnedHeuristics, createAutomationRule, getProcessHotspots, getMyPreferences, deleteMyPreference,
    dismissHeuristic, getHeuristicEvidence, // --- ADD NEW IMPORTS ---
    type AggregatedHeuristic, type AutomationRuleCreate, type UserActionPattern, type LearnedPreference, type HeuristicEvidence // --- ADD NEW TYPES ---
} from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import toast from "react-hot-toast";
import { ArrowRight, Sparkles, Loader2, Zap, BrainCircuit, Trash2, XCircle, Inbox, Check } from "lucide-react"; // --- ADD NEW ICONS ---
import { EmptyState } from '@/components/shared/EmptyState';
import { AdvancedRuleBuilder, type Policy } from "@/components/settings/AdvancedRuleBuilder";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { format, formatDistanceToNow, parseISO } from 'date-fns';

// --- Reusable Components for this page ---

const ConfidenceBar = ({ score }: { score: number }) => (
    <div className="w-full bg-gray-200 rounded-full h-2.5"><div className="bg-purple-accent h-2.5 rounded-full" style={{ width: `${score * 100}%` }}></div></div>
);

const getFriendlyCondition = (heuristic: AggregatedHeuristic): string => {
    const { exception_type, learned_condition } = heuristic;
    if (exception_type === "PriceMismatchException" && learned_condition.max_variance_percent) {
        return `Accept price mismatches up to ${learned_condition.max_variance_percent}%`;
    }
    if (exception_type === "QuantityMismatchException" && learned_condition.max_quantity_diff) {
        return `Accept quantity differences up to ${learned_condition.max_quantity_diff} units`;
    }
    return JSON.stringify(learned_condition);
}

const AutomationOpportunities = () => {
    const [heuristics, setHeuristics] = useState<AggregatedHeuristic[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [ruleToCreate, setRuleToCreate] = useState<AutomationRuleCreate | null>(null);

    // --- START: NEW STATE FOR EVIDENCE MODAL ---
    const [isEvidenceModalOpen, setIsEvidenceModalOpen] = useState(false);
    const [evidenceData, setEvidenceData] = useState<HeuristicEvidence[]>([]);
    const [isEvidenceLoading, setIsEvidenceLoading] = useState(false);
    // --- END: NEW STATE ---

    const fetchHeuristics = useCallback(() => {
        setIsLoading(true);
        getLearnedHeuristics().then(setHeuristics).finally(() => setIsLoading(false));
    }, []);

    useEffect(fetchHeuristics, [fetchHeuristics]);

    const handlePromoteClick = (heuristic: AggregatedHeuristic) => {
        const prefilledRule: AutomationRuleCreate = {
            rule_name: `Auto-approve ${heuristic.exception_type.replace('Exception','')} for ${heuristic.vendor_name}`,
            vendor_name: heuristic.vendor_name,
            conditions: {
                logical_operator: 'AND',
                conditions: [{ field: 'grand_total', operator: '<', value: 1000 }]
            },
            action: heuristic.resolution_action,
            is_active: true, source: 'suggested'
        };
        setRuleToCreate(prefilledRule);
        setIsModalOpen(true);
    };

    const handleCreateRule = async (e: FormEvent) => {
        e.preventDefault();
        if (!ruleToCreate) return;
        try {
            await createAutomationRule(ruleToCreate);
            toast.success("Automation rule created successfully!");
            setIsModalOpen(false);
            setRuleToCreate(null);
        } catch (error) {
            toast.error(`Failed to create rule: ${error instanceof Error ? error.message : "Unknown error"}`);
        }
    };

    // --- START: NEW HANDLERS FOR DISMISS AND EVIDENCE ---
    const handleDismiss = async (heuristicId: number) => {
        try {
            await dismissHeuristic(heuristicId);
            toast.success("Suggestion dismissed. The AI won't show this again.");
            fetchHeuristics(); // Refresh the list
        } catch {
            toast.error("Failed to dismiss suggestion.");
        }
    };

    const handleViewEvidence = async (heuristicId: number) => {
        setIsEvidenceModalOpen(true);
        setIsEvidenceLoading(true);
        try {
            const data = await getHeuristicEvidence(heuristicId);
            setEvidenceData(data);
        } catch {
            toast.error("Could not load evidence.");
            setIsEvidenceModalOpen(false);
        } finally {
            setIsEvidenceLoading(false);
        }
    };
    // --- END: NEW HANDLERS ---
    
    return (
        <Card>
            <CardHeader><CardTitle>Automation Opportunities</CardTitle><CardDescription>The AI has identified these patterns from your team&apos;s actions. High-confidence patterns are ideal for one-click automation.</CardDescription></CardHeader>
            <CardContent>
                <Table>
                    <TableHeader><TableRow><TableHead>Vendor & Exception</TableHead><TableHead>Learned Pattern</TableHead><TableHead>Confidence</TableHead><TableHead>Potential Impact</TableHead><TableHead className="text-right">Action</TableHead></TableRow></TableHeader>
                    <TableBody>
                        {/* --- START: MODIFIED TABLE BODY --- */}
                        {isLoading ? <TableRow><TableCell colSpan={5} className="text-center h-24"><Loader2 className="mx-auto w-6 h-6 animate-spin" /></TableCell></TableRow>
                        : heuristics.length === 0 ? 
                            <TableRow>
                                <TableCell colSpan={5}>
                                    <EmptyState 
                                        Icon={Inbox}
                                        title="No Automation Opportunities Yet"
                                        description="As you and your team resolve invoices in the workbench, the AI will identify recurring patterns and suggest automations here."
                                    />
                                </TableCell>
                            </TableRow>
                        : heuristics.map(h => (
                          <TableRow key={h.id}>
                            <TableCell><p className="font-medium">{h.vendor_name}</p><Badge variant="warning">{h.exception_type.replace('Exception', '')}</Badge></TableCell>
                            <TableCell>{getFriendlyCondition(h)}</TableCell>
                            <TableCell><div className="flex items-center gap-2"><ConfidenceBar score={h.confidence_score} /><span className="text-sm font-semibold">{(h.confidence_score * 100).toFixed(0)}%</span></div></TableCell>
                            <TableCell>
                                <button onClick={() => handleViewEvidence(parseInt(h.id.split('-')[2]))} className="underline hover:text-blue-primary">
                                    ~{h.potential_impact} invoices/mo
                                </button>
                            </TableCell>
                            <TableCell className="text-right">
                                <Button variant="ghost" size="sm" onClick={() => handleDismiss(parseInt(h.id.split('-')[2]))} title="Dismiss suggestion">
                                    <XCircle className="h-4 w-4 text-gray-400 hover:text-pink-destructive" />
                                </Button>
                                <Button variant="secondary" size="sm" onClick={() => handlePromoteClick(h)}>Promote <ArrowRight className="ml-2 h-4 w-4" /></Button>
                            </TableCell>
                          </TableRow>
                        ))}
                        {/* --- END: MODIFIED TABLE BODY --- */}
                    </TableBody>
                </Table>
                 {isModalOpen && ruleToCreate && <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title="Promote to Automation Rule"><form onSubmit={handleCreateRule} className="space-y-6"><p className="text-sm text-gray-600">The AI has pre-filled this rule. You can edit it before creating.</p><AdvancedRuleBuilder policy={ruleToCreate.conditions as unknown as Policy} onPolicyChange={newConditions => setRuleToCreate({...ruleToCreate, conditions: newConditions as unknown as Record<string, unknown>})} /><div className="flex justify-end gap-2 border-t pt-4 mt-4"><Button type="button" variant="secondary" onClick={() => setIsModalOpen(false)}>Cancel</Button><Button type="submit"><Sparkles className="mr-2 h-4 w-4" />Create Rule</Button></div></form></Modal>}
                 {/* --- START: EVIDENCE MODAL --- */}
                <Modal isOpen={isEvidenceModalOpen} onClose={() => setIsEvidenceModalOpen(false)} title="Evidence for Suggestion">
                    {isEvidenceLoading ? <div className="flex justify-center"><Loader2 className="w-6 h-6 animate-spin"/></div> :
                        <div>
                            <p className="text-sm text-gray-600 mb-4">This suggestion was generated based on the following manual approvals:</p>
                            <Table>
                                <TableHeader><TableRow><TableHead>Invoice ID</TableHead><TableHead>Approved By</TableHead><TableHead>Date</TableHead></TableRow></TableHeader>
                                <TableBody>
                                    {evidenceData.map(e => (
                                        <TableRow key={e.invoice_id}>
                                            <TableCell className="font-mono">{e.invoice_id}</TableCell>
                                            <TableCell>{e.user}</TableCell>
                                            <TableCell>{format(parseISO(e.approval_date), 'MMM d, yyyy')}</TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </div>
                    }
                </Modal>
                {/* --- END: EVIDENCE MODAL --- */}
            </CardContent>
        </Card>
    );
}

const ProcessHotspots = () => {
    const [hotspots, setHotspots] = useState<UserActionPattern[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    useEffect(() => { getProcessHotspots().then(setHotspots).finally(() => setIsLoading(false)); }, []);

    return (
        <Card>
            <CardHeader><CardTitle>Process Hotspots</CardTitle><CardDescription>The system has detected recurring manual activities that could be optimized.</CardDescription></CardHeader>
            <CardContent>
                <Table>
                    <TableHeader><TableRow><TableHead>Inefficiency</TableHead><TableHead>Entity (e.g., Vendor)</TableHead><TableHead>Frequency</TableHead><TableHead>Last Detected</TableHead></TableRow></TableHeader>
                    <TableBody>
                        {/* --- START: MODIFIED TABLE BODY --- */}
                        {isLoading ? <TableRow><TableCell colSpan={4} className="text-center h-24"><Loader2 className="mx-auto w-6 h-6 animate-spin" /></TableCell></TableRow>
                        : hotspots.length === 0 ? 
                            <TableRow>
                                <TableCell colSpan={4}>
                                    <EmptyState
                                        Icon={Check}
                                        title="No Process Hotspots Detected"
                                        description="The system hasn't found any significant process inefficiencies in the last 30 days. Keep up the great work!"
                                    />
                                </TableCell>
                            </TableRow>
                        : hotspots.map(h => (
                          <TableRow key={h.id}>
                            <TableCell><Badge variant="info">{h.pattern_type.replace(/_/g, ' ')}</Badge></TableCell>
                            <TableCell className="font-medium">{h.entity_name}</TableCell>
                            <TableCell>{h.count} times in last 30d</TableCell>
                            <TableCell>{formatDistanceToNow(new Date(h.last_detected), { addSuffix: true })}</TableCell>
                          </TableRow>
                        ))}
                        {/* --- END: MODIFIED TABLE BODY --- */}
                    </TableBody>
                </Table>
            </CardContent>
        </Card>
    );
}

const MyLearnedPreferences = () => {
    const [preferences, setPreferences] = useState<LearnedPreference[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const fetchPrefs = useCallback(() => { getMyPreferences().then(setPreferences).finally(() => setIsLoading(false)); }, []);
    useEffect(fetchPrefs, [fetchPrefs]);

    const handleDelete = async (id: number) => {
        if (!window.confirm("Are you sure you want the AI to forget this preference?")) return;
        try {
            await deleteMyPreference(id);
            toast.success("Preference deleted.");
            fetchPrefs();
        } catch { toast.error("Failed to delete preference."); }
    };
    
    return (
        <Card>
            <CardHeader><CardTitle>My Learned Preferences</CardTitle><CardDescription>A list of preferences you have explicitly taught the AI. You can manage them here.</CardDescription></CardHeader>
            <CardContent>
                <Table>
                    <TableHeader><TableRow><TableHead>Type</TableHead><TableHead>Context</TableHead><TableHead>Value</TableHead><TableHead className="text-right">Action</TableHead></TableRow></TableHeader>
                    <TableBody>
                         {/* --- START: MODIFIED TABLE BODY --- */}
                         {isLoading ? <TableRow><TableCell colSpan={4} className="text-center h-24"><Loader2 className="mx-auto w-6 h-6 animate-spin" /></TableCell></TableRow>
                         : preferences.length === 0 ? 
                            <TableRow>
                                <TableCell colSpan={4}>
                                    <EmptyState
                                        Icon={BrainCircuit}
                                        title="You Haven't Taught Me Anything Yet"
                                        description="Use the AI Manager to save preferences, like a specific contact email for a vendor, and it will appear here for you to manage."
                                    />
                                </TableCell>
                            </TableRow>
                         : preferences.map(p => (
                            <TableRow key={p.id}>
                                <TableCell><Badge variant="default">{p.preference_type.replace(/_/g, ' ')}</Badge></TableCell>
                                <TableCell className="font-medium">{p.context_key}</TableCell>
                                <TableCell className="font-mono text-sm">{p.preference_value}</TableCell>
                                <TableCell className="text-right"><Button variant="ghost" size="sm" onClick={() => handleDelete(p.id)}><Trash2 className="h-4 w-4 text-pink-destructive" /></Button></TableCell>
                            </TableRow>
                         ))}
                         {/* --- END: MODIFIED TABLE BODY --- */}
                    </TableBody>
                </Table>
            </CardContent>
        </Card>
    );
}

// --- Main Page Component ---
export default function AiInsightsPage() {
    return (
        <div className="space-y-6">
            <Tabs defaultValue="opportunities" className="w-full">
                <TabsList className="grid w-full grid-cols-3">
                    <TabsTrigger value="opportunities"><Sparkles className="mr-2 h-4 w-4" />Automation Opportunities</TabsTrigger>
                    <TabsTrigger value="hotspots"><Zap className="mr-2 h-4 w-4" />Process Hotspots</TabsTrigger>
                    <TabsTrigger value="preferences"><BrainCircuit className="mr-2 h-4 w-4" />My Learned Preferences</TabsTrigger>
                </TabsList>
                <TabsContent value="opportunities" className="mt-4"><AutomationOpportunities /></TabsContent>
                <TabsContent value="hotspots" className="mt-4"><ProcessHotspots /></TabsContent>
                <TabsContent value="preferences" className="mt-4"><MyLearnedPreferences /></TabsContent>
            </Tabs>
        </div>
    );
} 