"use client";
import { useState, useEffect, useMemo, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { type InvoiceSummary, searchInvoices, createPaymentBatch, batchMarkAsPaid, batchRematchInvoices, batchUpdateInvoiceStatus, type FilterCondition, exportDocuments, getQueueSummary, type QueueSummary } from '@/lib/api';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/Table';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Checkbox } from '@/components/ui/Checkbox';
import { Modal } from '@/components/ui/Modal';
import { Eye, CheckCircle, Loader2, IndianRupee, RefreshCw, Search, X, AlertCircle, Download, Info, Clock, ShieldCheck, Archive, Inbox, HelpCircle, FileWarning } from 'lucide-react';
import { format, parseISO, formatDistanceToNowStrict } from 'date-fns';
import toast from 'react-hot-toast';
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { getMatchingPolicies } from '@/lib/api';
import { useAppContext } from '@/lib/AppContext';
import { TabSummaryCard } from '@/components/explorer/TabSummaryCard';
import { EmptyState } from '@/components/shared/EmptyState';
import { Tooltip } from '@/components/ui/Tooltip';
import { cn } from "@/lib/utils";

type Invoice = InvoiceSummary & {
    payment_batch_id?: string;
};

const PermissionInfoIcon = ({ invoiceId }: { invoiceId: number }) => {
    const [policies, setPolicies] = useState<string[]>([]);
    const [isLoading, setIsLoading] = useState(false);

    const fetchPolicies = () => {
        setIsLoading(true);
        getMatchingPolicies(invoiceId).then(setPolicies).finally(() => setIsLoading(false));
    };

    const policyText = policies.join(', ');

    return (
        <span onMouseOver={fetchPolicies} title={isLoading ? "Loading..." : `Visible due to policies: ${policyText}`}>
            <Info className="h-4 w-4 text-gray-400 hover:text-blue-primary cursor-pointer" />
        </span>
    );
};

// --- START: MODIFIED TABS_CONFIG CONSTANT ---
// We will reorder this array and add a new `isSuccess` property.
const TABS_CONFIG = [
    { value: 'needs_review', label: 'Needs Review', statuses: ['needs_review'] },
    { value: 'pending_response', label: 'Pending Response', statuses: ['pending_vendor_response', 'pending_internal_response'] },
    { value: 'on_hold', label: 'On Hold', statuses: ['on_hold'] },
    { value: 'qa_approval', label: 'QA Approval', statuses: ['qa_approval'] },
    { value: 'rejected', label: 'Rejected', statuses: ['rejected'] },
    // Add a flag to identify our special "success" tabs
    { value: 'matched', label: 'Matched', statuses: ['matched'], isSuccess: true },
    { value: 'payments', label: 'Payments', statuses: ['pending_payment', 'paid'], isSuccess: true },
];
// --- END: MODIFIED TABS_CONFIG CONSTANT ---

// --- START: New and improved StatusAndDetails component ---
const StatusAndDetails = ({ inv, isGlobalSearch, activeTab }: { inv: Invoice; isGlobalSearch: boolean; activeTab: string }) => {
    
    const formatCategory = (category: string | null | undefined) => {
        if (!category) return 'Needs Review';
        return category.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    };

    const getCategoryIcon = (category: string | null | undefined) => {
        switch (category) {
            case 'missing_document': return FileWarning;
            case 'policy_violation': return HelpCircle;
            case 'data_mismatch': return AlertCircle;
            default: return AlertCircle;
        }
    };

    if (inv.status === 'needs_review') {
        const category = inv.review_category;
        const Icon = getCategoryIcon(category);
        
        const tooltipText = (
            <div>
                <p className="font-semibold">Reason for Review:</p>
                <p>{formatCategory(category)}</p>
            </div>
        );

        return (
            <Tooltip text={tooltipText}>
                <div className="flex items-center gap-1.5 cursor-pointer text-orange-warning hover:text-orange-700 font-semibold">
                    <Icon className="w-4 h-4" />
                    <span className="text-sm">Needs Review</span>
                </div>
            </Tooltip>
        );
    }
    
    if (inv.status === 'on_hold' && inv.hold_until) {
        const remainingTime = formatDistanceToNowStrict(parseISO(inv.hold_until), { addSuffix: true });
        const tooltipText = `On hold until ${format(parseISO(inv.hold_until), 'MMM d, yyyy')}`;

        return (
             <Tooltip text={tooltipText}>
                <div className="flex items-center gap-1.5 cursor-pointer text-blue-primary hover:text-blue-700 font-semibold">
                    <Clock className="w-4 h-4" />
                    <span className="text-sm">On Hold ({remainingTime})</span>
                </div>
            </Tooltip>
        );
    }

    if (inv.status === 'pending_payment' && inv.payment_batch_id) {
        return (
            <Tooltip text={`Part of batch ${inv.payment_batch_id}`}>
                <div className="flex items-center gap-1.5 cursor-pointer text-purple-accent hover:text-purple-700 font-semibold">
                    <IndianRupee className="w-4 h-4" />
                    <span className="text-sm">Pending Payment</span>
                </div>
            </Tooltip>
        );
    }

    if (isGlobalSearch) {
        const getStatusVariant = (status: string): "warning" | "success" | "default" | "destructive" | "info" => {
            if (status === 'needs_review') return 'warning';
            if (status === 'matched' || status === 'paid') return 'success';
            if (status.includes('pending') || status === 'on_hold' || status === 'qa_approval') return 'info';
            if (status === 'rejected') return 'destructive';
            return 'default';
        };
        
        return (
             <Badge variant={getStatusVariant(inv.status)} className="capitalize w-fit">
                {inv.status.replace(/_/g, ' ')}
            </Badge>
        );
    }
    
    // For specific tabs, only show the badge if the status is not the primary one for that tab
    // (e.g., show "Paid" badge in the "Payments" tab, but not "Pending Payment")
    const tabConfig = TABS_CONFIG.find(t => t.value === activeTab);
    if (tabConfig && tabConfig.statuses.length > 1 && tabConfig.statuses[0] !== inv.status) {
        return (
            <Badge variant="success" className="capitalize w-fit">
                {inv.status.replace(/_/g, ' ')}
            </Badge>
        );
    }

    return <span className="text-gray-400">-</span>;
};
// --- END: New StatusAndDetails component ---

// --- START: NEW EMPTY STATE RENDER LOGIC ---
const renderEmptyState = (isLoading: boolean, activeTab: string, searchTerm: string) => {
    if (isLoading) {
        return (
            <TableRow>
                <TableCell colSpan={7} className="text-center h-48">
                    <Loader2 className="mx-auto h-6 w-6 animate-spin"/>
                </TableCell>
            </TableRow>
        );
    }

    const tabLabel = TABS_CONFIG.find(t => t.value === activeTab)?.label || 'queue';

    if (searchTerm) {
        return (
            <TableRow>
                <TableCell colSpan={7}>
                    <EmptyState
                        Icon={Archive}
                        title="No Results Found"
                        description={`Your search for "${searchTerm}" did not match any invoices in the ${tabLabel} queue.`}
                    />
                </TableCell>
            </TableRow>
        );
    }

    return (
        <TableRow>
            <TableCell colSpan={7}>
                <EmptyState
                    Icon={Inbox}
                    title={`The ${tabLabel} Queue is Clear`}
                    description="There are no invoices currently in this state. Great job!"
                />
            </TableCell>
        </TableRow>
    );
}
// --- END: NEW EMPTY STATE RENDER LOGIC ---


export default function InvoiceExplorerPage() {
    const router = useRouter();
    const { currentUser } = useAppContext();
    const [activeTab, setActiveTab] = useState('needs_review');
    const [results, setResults] = useState<Invoice[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isActing, setIsActing] = useState(false);
    const [selectedRows, setSelectedRows] = useState<Record<number, boolean>>({});
    
    const [searchTerm, setSearchTerm] = useState('');
    const [exceptionFilter, setExceptionFilter] = useState('');
    
    const [isExportModalOpen, setIsExportModalOpen] = useState(false);
    const [exportFormat, setExportFormat] = useState<'csv' | 'xlsx'>('csv');
    const [isExporting, setIsExporting] = useState(false);

    // --- NEW STATE FOR GLOBAL SEARCH ---
    const [isGlobalSearch, setIsGlobalSearch] = useState(false);
    
    // --- NEW STATE FOR SUMMARY DATA ---
    const [summaryData, setSummaryData] = useState<QueueSummary | null>(null);
    const [isSummaryLoading, setIsSummaryLoading] = useState(true);
    
    const selectedIds = useMemo(() => Object.keys(selectedRows).filter(id => selectedRows[Number(id)]).map(Number), [selectedRows]);

    const fetchInvoices = useCallback(async () => {
        setIsLoading(true);
        setSelectedRows({});
        try {
            const tabConfig = TABS_CONFIG.find(t => t.value === activeTab);
            if (!tabConfig && !isGlobalSearch) return;

            const filters: FilterCondition[] = [];
            if (!isGlobalSearch && tabConfig) {
                filters.push({ field: 'status', operator: 'in', value: tabConfig.statuses });
            }
            
            if (exceptionFilter && activeTab === 'needs_review') {
                filters.push({ field: 'review_category', operator: 'equals', value: exceptionFilter });
            }

            const data = await searchInvoices({ 
                filters, 
                search_term: searchTerm || undefined,
                sort_by: 'invoice_date', 
                sort_order: 'desc' 
            });
            setResults(data);
        } catch (error) {
            toast.error(`Failed to fetch invoices: ${error instanceof Error ? error.message : "Check console"}`);
        } finally {
            setIsLoading(false);
        }
    }, [activeTab, searchTerm, exceptionFilter, isGlobalSearch]);

    useEffect(() => {
        const timer = setTimeout(() => {
            fetchInvoices();
        }, 300);
        return () => clearTimeout(timer);
    }, [fetchInvoices]);

    // --- NEW EFFECT TO FETCH SUMMARY ---
    useEffect(() => {
        if (isGlobalSearch) {
            setSummaryData(null); // No summary for global search
            return;
        }

        const tabConfig = TABS_CONFIG.find(t => t.value === activeTab);
        if (tabConfig) {
            setIsSummaryLoading(true);
            getQueueSummary(tabConfig.statuses)
                .then(setSummaryData)
                .catch(() => toast.error('Failed to load queue summary.'))
                .finally(() => setIsSummaryLoading(false));
        }
    }, [activeTab, isGlobalSearch]);

    const handleTabChange = (newTab: string) => {
        setActiveTab(newTab);
        setSearchTerm('');
        setExceptionFilter('');
        setIsGlobalSearch(false); // Disable global search when a tab is clicked
    };

    const handleExport = async () => {
        if (isExporting) return;
        setIsExporting(true);
        
        try {
            const tabConfig = TABS_CONFIG.find(t => t.value === activeTab);
            const filters: FilterCondition[] = [];
            if (!isGlobalSearch && tabConfig) {
                filters.push({ field: 'status', operator: 'in', value: tabConfig.statuses });
            }
            
            if (exceptionFilter && activeTab === 'needs_review') {
                filters.push({ field: 'review_category', operator: 'equals', value: exceptionFilter });
            }

            await exportDocuments({ 
                filters, 
                search_term: searchTerm || undefined,
                sort_by: 'invoice_date', 
                sort_order: 'desc' 
            }, exportFormat);
            
            toast.success(`Export completed! Check your downloads folder.`);
            setIsExportModalOpen(false);
        } catch (error) {
            toast.error(`Export failed: ${error instanceof Error ? error.message : "Unknown error"}`);
        } finally {
            setIsExporting(false);
        }
    };

    const handleBulkAction = async (actionType?: 'create_batch' | 'review' | 'mark_paid' | 'rematch' | 'send_to_qa') => {
        if (selectedIds.length === 0) return;
        setIsActing(true);
        
        try {
            let res;
            let effectiveAction = actionType;
            if(!effectiveAction) {
                switch(activeTab) {
                    case 'needs_review': case 'pending_response': case 'on_hold': effectiveAction = 'rematch'; break;
                    case 'matched': effectiveAction = 'send_to_qa'; break;
                    case 'qa_approval': effectiveAction = 'create_batch'; break;
                    case 'payments': effectiveAction = 'mark_paid'; break;
                }
            }
            
            switch (effectiveAction) {
                case 'rematch': res = await batchRematchInvoices(selectedIds); toast.success(res.message); break;
                case 'send_to_qa': res = await batchUpdateInvoiceStatus({invoice_ids: selectedIds, new_status: 'qa_approval', reason: 'Bulk action: Sent to QA Approval'}); toast.success(res.message); break;
                case 'create_batch': res = await createPaymentBatch(selectedIds); toast.success(`Payment batch ${res.batch_id} created!`); break;
                case 'mark_paid': res = await batchMarkAsPaid(selectedIds); toast.success(res.message); break;
                case 'review': res = await batchUpdateInvoiceStatus({invoice_ids: selectedIds, new_status: 'needs_review', reason: 'Manually moved to review from explorer'}); toast.success(res.message); break;
                default: toast.error("No bulk action available for this tab.");
            }
            fetchInvoices();
        } catch(error) {
            toast.error(`Action failed: ${error instanceof Error ? error.message : "Unknown error"}`);
        } finally {
            setIsActing(false);
        }
    };

    const renderBulkActionButton = () => {
        const buttonClass = "flex items-center gap-2";
        if (isGlobalSearch) return null; // No bulk actions in global search view
        switch (activeTab) {
            case 'needs_review': case 'pending_response': case 'on_hold': return <Button onClick={() => handleBulkAction('rematch')} disabled={isActing || selectedIds.length === 0} className={buttonClass}><RefreshCw className="h-4 w-4" />Rematch Selected</Button>;
            case 'matched': return <div className="flex gap-2"><Button onClick={() => handleBulkAction('send_to_qa')} disabled={isActing || selectedIds.length === 0} className={buttonClass}><ShieldCheck className="h-4 w-4" />Send to QA</Button><Button onClick={() => handleBulkAction('review')} disabled={isActing || selectedIds.length === 0} className={buttonClass} variant="secondary"><AlertCircle className="h-4 w-4" />Put in Review</Button></div>;
            case 'qa_approval': return <div className="flex gap-2"><Button onClick={() => handleBulkAction('create_batch')} disabled={isActing || selectedIds.length === 0} className={buttonClass}><IndianRupee className="h-4 w-4" />Create Payment Batch</Button><Button onClick={() => handleBulkAction('review')} disabled={isActing || selectedIds.length === 0} className={buttonClass} variant="secondary"><AlertCircle className="h-4 w-4" />Return to Review</Button></div>;
            case 'payments': return <Button onClick={() => handleBulkAction('mark_paid')} disabled={isActing || selectedIds.length === 0} className={buttonClass}><CheckCircle className="h-4 w-4" />Mark as Paid</Button>;
            default: return null;
        }
    };
    
    const renderFilterBar = () => (
        <div className="flex flex-wrap gap-4 items-center mb-4 p-4 bg-gray-50 rounded-lg border">
            <div className="relative flex-grow min-w-[250px]">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-500" />
                <Input placeholder="Search by Invoice ID or Vendor..." value={searchTerm} onChange={e => setSearchTerm(e.target.value)} className="pl-10"/>
            </div>
            {/* --- Global Search Checkbox --- */}
            <div className="flex items-center space-x-2">
                <Checkbox id="global-search" checked={isGlobalSearch} onCheckedChange={(checked) => setIsGlobalSearch(!!checked)} />
                <label htmlFor="global-search" className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70">
                    Search all tabs
                </label>
            </div>

            {activeTab === 'needs_review' && !isGlobalSearch && (
                <div className="flex-grow min-w-[200px]">
                    <select value={exceptionFilter} onChange={e => setExceptionFilter(e.target.value)} className="flex h-10 w-full items-center justify-between rounded-md border border-gray-light bg-white px-3 py-2 text-sm">
                        <option value="">All Exception Types</option>
                        <option value="data_mismatch">Data Mismatch</option>
                        <option value="missing_document">Missing Document</option>
                        <option value="policy_violation">Policy Violation</option>
                    </select>
                </div>
            )}
            <div className="text-sm font-medium text-gray-600">{isLoading ? 'Searching...' : `${results.length} results found`}</div>
            {(searchTerm || exceptionFilter) && ( <Button variant="ghost" size="sm" onClick={() => { setSearchTerm(''); setExceptionFilter(''); }}><X className="mr-2 h-4 w-4" /> Clear Filters</Button> )}
        </div>
    );

    return (
        <div className="space-y-6">
            <Tabs value={isGlobalSearch ? "" : activeTab} onValueChange={handleTabChange} className="w-full">
                {/* --- START: MODIFIED TABS LIST WITH CONDITIONAL STYLING --- */}
                <TabsList className="grid w-full grid-cols-7">
                    {TABS_CONFIG.map(tab => (
                        <TabsTrigger 
                            key={tab.value} 
                            value={tab.value}
                            className={cn(
                                "data-[state=active]:shadow-none data-[state=active]:border-b-2",
                                tab.isSuccess 
                                    ? "data-[state=active]:border-green-success data-[state=active]:text-green-success data-[state=active]:bg-green-50"
                                    : "data-[state=active]:border-blue-primary data-[state=active]:text-blue-primary"
                            )}
                        >
                            {tab.label}
                        </TabsTrigger>
                    ))}
                </TabsList>
                {/* --- END: MODIFIED TABS LIST --- */}
                
                {/* --- RENDER THE NEW SUMMARY CARD --- */}
                {!isGlobalSearch && <TabSummaryCard summary={summaryData} isLoading={isSummaryLoading} />}
                
                <Card className="mt-4">
                    <CardHeader>
                        <div className="flex justify-between items-center">
                            <div>
                                <CardTitle>{isGlobalSearch ? 'Global Search Results' : `${TABS_CONFIG.find(t => t.value === activeTab)?.label} Invoices`}</CardTitle>
                                <CardDescription>Manage and review invoices based on their current status in the workflow.</CardDescription>
                            </div>
                            <div className="flex gap-2">
                                <Button onClick={() => setIsExportModalOpen(true)} variant="secondary" size="sm" className="flex items-center gap-2"><Download className="h-4 w-4" />Export</Button>
                                {renderBulkActionButton()}
                            </div>
                        </div>
                    </CardHeader>
                    <CardContent className="pt-0">
                        {renderFilterBar()}
                        <div className="flex justify-between items-center mb-4">
                            <div className="text-sm font-medium text-gray-600">{selectedIds.length > 0 && `${selectedIds.length} selected`}</div>
                        </div>
                        <div className="border rounded-lg overflow-hidden">
                            <Table>
                                <TableHeader>
                                    <TableRow>
                                        <TableHead className="w-12"><Checkbox checked={selectedIds.length === results.length && results.length > 0} onCheckedChange={(c) => setSelectedRows(c ? Object.fromEntries(results.map(r => [r.id, true])) : {})} /></TableHead>
                                        <TableHead>Invoice ID</TableHead>
                                        <TableHead>Vendor</TableHead>
                                        <TableHead>Date</TableHead>
                                        <TableHead>Status & Details</TableHead>
                                        <TableHead className="text-right">Total</TableHead>
                                        <TableHead className="text-center">Action</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {/* --- START: MODIFIED TABLE BODY --- */}
                                    {results.length > 0 ? (
                                        results.map(inv => (
                                            <TableRow key={inv.id} data-state={selectedRows[inv.id] ? 'selected' : ''}>
                                                <TableCell><Checkbox checked={selectedRows[inv.id] || false} onCheckedChange={(c) => setSelectedRows(prev => ({ ...prev, [inv.id]: !!c }))} /></TableCell>
                                                <TableCell className="font-medium">
                                                    <div className="flex items-center gap-2">
                                                        {inv.invoice_id}
                                                        {currentUser?.role.name !== 'admin' && (<PermissionInfoIcon invoiceId={inv.id} />)}
                                                    </div>
                                                </TableCell>
                                                <TableCell>{inv.vendor_name}</TableCell>
                                                <TableCell>{inv.invoice_date ? format(parseISO(String(inv.invoice_date)), 'MMM d, yyyy') : 'N/A'}</TableCell>
                                                <TableCell>
                                                    {/* --- Pass activeTab to the component --- */}
                                                    <StatusAndDetails inv={inv} isGlobalSearch={isGlobalSearch} activeTab={activeTab} />
                                                </TableCell>
                                                <TableCell className="text-right font-medium">₹{inv.grand_total?.toFixed(2)}</TableCell>
                                                <TableCell className="text-center">
                                                    <Button variant="ghost" size="sm" onClick={() => router.push(`/resolution-workbench?invoiceId=${inv.invoice_id}`)}><Eye className="h-4 w-4" /></Button>
                                                </TableCell>
                                            </TableRow>
                                        ))
                                    ) : (
                                        renderEmptyState(isLoading, activeTab, searchTerm)
                                    )}
                                    {/* --- END: MODIFIED TABLE BODY --- */}
                                </TableBody>
                            </Table>
                        </div>
                    </CardContent>
                </Card>
            </Tabs>
            
            <Modal isOpen={isExportModalOpen} onClose={() => setIsExportModalOpen(false)} title="Export Invoices">
                <div className="space-y-4">
                    <div>
                        <label htmlFor="export-format" className="block text-sm font-medium mb-2">Export Format:</label>
                        <select id="export-format" value={exportFormat} onChange={e => setExportFormat(e.target.value as 'csv' | 'xlsx')} className="w-full p-2 border rounded">
                            <option value="csv">CSV Files (Zipped)</option>
                            <option value="xlsx">Excel Workbook (.xlsx)</option>
                        </select>
                    </div>
                    <div className="flex gap-2">
                        <Button onClick={handleExport} disabled={isExporting} className="flex-1">
                            {isExporting ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Download className="h-4 w-4 mr-2" />}
                            Export
                        </Button>
                        <Button variant="secondary" onClick={() => setIsExportModalOpen(false)}>Cancel</Button>
                    </div>
                </div>
            </Modal>
        </div>
    );
} 