"use client";
import React, { useState, useEffect, Suspense, useCallback } from 'react';
import { useSearchParams, useRouter, usePathname } from 'next/navigation';
import { InvoiceList } from '@/components/shared/InvoiceList';
import { type ComparisonData, getComparisonData, updateInvoiceStatus, type InvoiceSummary, getInvoiceByStringId, putInvoiceOnHold, getInvoices } from '@/lib/api';
import { useAppContext } from '@/lib/AppContext';
import { Loader2, FileSearch, ArrowLeft, Clock, Pause, X, Check, ShieldCheck, ArrowRight, Search } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/Tabs';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import toast from 'react-hot-toast';
import { ReviewResolveTab } from '@/components/workbench/ReviewResolveTab';
import { MatchVisualizerTab } from '@/components/workbench/MatchVisualizerTab';
import { WorkflowAuditTab } from '@/components/workbench/WorkflowAuditTab';
import { DeductionAnalysisTab } from '@/components/workbench/DeductionAnalysisTab';
import { Modal } from '@/components/ui/Modal';
import { Textarea } from '@/components/ui/Textarea';

function WorkbenchContent() {
    const { setCurrentInvoiceId } = useAppContext();
    const searchParams = useSearchParams();
    const router = useRouter();
    const pathname = usePathname();
    
    const [activeInvoice, setActiveInvoice] = useState<InvoiceSummary | null>(null);
    const [comparisonData, setComparisonData] = useState<ComparisonData | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [queueRefreshKey, setQueueRefreshKey] = useState(0);
    const [dataRefreshTrigger, setDataRefreshTrigger] = useState(0);
    const [isHoldModalOpen, setIsHoldModalOpen] = useState(false);
    const [holdDuration] = useState(7);
    const [holdReason, setHoldReason] = useState('');
    const [searchTerm, setSearchTerm] = useState('');
    
    // Navigation state
    const [invoiceQueue, setInvoiceQueue] = useState<string[]>([]);
    const [currentQueueIndex, setCurrentQueueIndex] = useState(-1);



    const forceDataRefresh = useCallback(() => setDataRefreshTrigger(prev => prev + 1), []);
    const invoiceIdFromUrl = searchParams.get('invoiceId');

    // Fetch invoice queue for navigation
    useEffect(() => {
        getInvoices('needs_review')
            .then(invoices => {
                const ids = invoices.map(inv => inv.invoice_id);
                setInvoiceQueue(ids);
            })
            .catch(() => setInvoiceQueue([]));
    }, [queueRefreshKey]); // Re-fetch when queue changes

    // Update current index when URL or queue changes
    useEffect(() => {
        if (invoiceIdFromUrl && invoiceQueue.length > 0) {
            const index = invoiceQueue.indexOf(invoiceIdFromUrl);
            setCurrentQueueIndex(index);
        } else {
            setCurrentQueueIndex(-1);
        }
    }, [invoiceIdFromUrl, invoiceQueue]);

    useEffect(() => {
        if (invoiceIdFromUrl) {
            setIsLoading(true);
            getInvoiceByStringId(invoiceIdFromUrl)
                .then(invoiceData => {
                    setActiveInvoice(invoiceData);
                    setCurrentInvoiceId(invoiceData.invoice_id);
                })
                .catch(() => {
                    toast.error(`Could not find invoice: ${invoiceIdFromUrl}`);
                    router.push(pathname);
                });
        } else {
            setActiveInvoice(null);
            setComparisonData(null);
            setCurrentInvoiceId(null);
        }
    }, [invoiceIdFromUrl, setCurrentInvoiceId, router, pathname]);

    useEffect(() => {
        if (activeInvoice) {
            setIsLoading(true);
            setComparisonData(null);
            getComparisonData(activeInvoice.id)
                .then(setComparisonData)
                .catch(err => toast.error(`Error loading details: ${err.message}`))
                .finally(() => setIsLoading(false));
        } else {
            setIsLoading(false);
        }
    }, [activeInvoice, dataRefreshTrigger]);

    const handleInvoiceSelect = (invoice: InvoiceSummary) => {
        router.push(`${pathname}?invoiceId=${invoice.invoice_id}`);
    };

    const handleCloseDetailView = useCallback(() => {
        router.push(pathname);
    }, [router, pathname]);

    const handleActionComplete = useCallback(() => {
        setQueueRefreshKey(prev => prev + 1);
        handleCloseDetailView();
    }, [handleCloseDetailView]);

    // Navigation handlers
    const handleNavigate = (direction: 'next' | 'prev') => {
        const newIndex = direction === 'next' ? currentQueueIndex + 1 : currentQueueIndex - 1;
        if (newIndex >= 0 && newIndex < invoiceQueue.length) {
            const nextInvoiceId = invoiceQueue[newIndex];
            router.push(`${pathname}?invoiceId=${nextInvoiceId}`);
        }
    };

    // --- START: MODIFIED STATUS UPDATE HANDLER ---
    const handleStatusUpdate = async (newStatus: 'matched' | 'rejected' | 'qa_approval') => {
        if (!activeInvoice) return;
        setIsSubmitting(true);
        const reason = `Manually updated to ${newStatus} via Workbench`;
        try {
            await updateInvoiceStatus(activeInvoice.invoice_id, { 
                new_status: newStatus, 
                reason,
                version: 1 // Add version field for concurrency control
            });
            toast.success(`Invoice successfully updated.`);
            handleActionComplete();
        } catch (error) {
             toast.error(`Failed to update: ${error instanceof Error ? error.message : "Unknown error"}`);
        } finally {
            setIsSubmitting(false);
        }
    };
    // --- END: MODIFIED STATUS UPDATE HANDLER ---

    const handleHoldSubmit = async () => {
        if (!activeInvoice) return;
        setIsSubmitting(true);
        setIsHoldModalOpen(false);
        try {
            await putInvoiceOnHold(activeInvoice.id, holdDuration);
            toast.success(`Invoice placed on hold for ${holdDuration} days.`);
            handleActionComplete();
        } catch (error) {
            toast.error(`Failed to place on hold: ${error instanceof Error ? error.message : "Unknown error"}`);
        } finally {
            setIsSubmitting(false);
            setHoldReason('');
        }
    };

    // --- NEW CONDITIONAL RENDER LOGIC ---

    if (invoiceIdFromUrl) {
        if (isLoading || !comparisonData || !activeInvoice) {
            return (
                <div className="flex items-center justify-center h-64">
                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-purple-600"></div>
                </div>
            );
        }

        if (!activeInvoice) {
            return (
                <div className="text-center py-8 text-gray-500">
                    Invoice not found or no access
                </div>
            );
        }

        return (
            <div className="flex flex-col h-full">
                {/* --- START: MODIFIED HEADER SECTION --- */}
                <div className="flex-shrink-0 bg-white p-4 rounded-lg border flex justify-between items-center sticky top-0 z-10 mb-4">
                    <div className="flex items-center gap-3">
                        <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => router.push('/resolution-workbench')}
                            className="flex items-center gap-2"
                        >
                            <ArrowLeft className="h-4 w-4" />
                            Back to Queue
                        </Button>
                        <div className="flex items-center gap-2">
                            <h1 className="text-xl font-bold text-black">Invoice</h1>
                            <Badge variant="default" className="text-purple-600 border-purple-200">
                                {activeInvoice.invoice_id}
                            </Badge>
                            {/* Navigation controls */}
                            <div className="flex items-center border rounded-md ml-2">
                                <Button 
                                    variant="ghost" 
                                    size="sm" 
                                    onClick={() => handleNavigate('prev')} 
                                    disabled={currentQueueIndex <= 0} 
                                    className="rounded-r-none border-r"
                                >
                                    <ArrowLeft className="h-4 w-4" />
                                </Button>
                                <span className="text-xs px-2 text-gray-600 font-medium">
                                    {currentQueueIndex + 1} of {invoiceQueue.length}
                                </span>
                                <Button 
                                    variant="ghost" 
                                    size="sm" 
                                    onClick={() => handleNavigate('next')} 
                                    disabled={currentQueueIndex < 0 || currentQueueIndex >= invoiceQueue.length - 1} 
                                    className="rounded-l-none border-l"
                                >
                                    <ArrowRight className="h-4 w-4" />
                                </Button>
                            </div>
                            {activeInvoice.sla_status === 'breached' && (
                                <div className="flex items-center gap-1 text-red-600 animate-pulse">
                                    <Clock className="h-4 w-4" />
                                    <span className="text-sm font-medium">SLA Breach</span>
                                </div>
                            )}
                        </div>
                    </div>
                    {/* --- START: NEW STATE-AWARE ACTION BUTTONS --- */}
                    <div className="flex items-center gap-2">
                        <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setIsHoldModalOpen(true)}
                            disabled={isSubmitting || ['on_hold', 'paid', 'rejected'].includes(activeInvoice.status)}
                            className="flex items-center gap-2"
                            title={['on_hold', 'paid', 'rejected'].includes(activeInvoice.status) ? `Cannot hold an invoice with status: ${activeInvoice.status}` : 'Place invoice on hold'}
                        >
                            <Pause className="h-4 w-4" />
                            Hold
                        </Button>
                        <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleStatusUpdate('qa_approval')}
                            disabled={isSubmitting || !['matched'].includes(activeInvoice.status)}
                            className="flex items-center gap-2"
                            title={!['matched'].includes(activeInvoice.status) ? `Only matched invoices can be sent to QA` : 'Send to Quality Assurance'}
                        >
                            <ShieldCheck className="h-4 w-4" />
                            Send to QA
                        </Button>
                        <div className="flex items-center gap-2">
                            <Button
                                variant="destructive"
                                size="sm"
                                onClick={() => handleStatusUpdate('rejected')}
                                disabled={isSubmitting || ['rejected', 'paid'].includes(activeInvoice.status)}
                                className="flex items-center gap-2"
                                title={['rejected', 'paid'].includes(activeInvoice.status) ? `Cannot reject a paid or already rejected invoice` : 'Reject this invoice'}
                            >
                                <X className="h-4 w-4" />
                                Reject
                            </Button>
                            <Button
                                variant="success"
                                size="sm"
                                onClick={() => handleStatusUpdate('matched')}
                                disabled={isSubmitting || !['needs_review', 'pending_vendor_response', 'pending_internal_response', 'on_hold', 'qa_approval'].includes(activeInvoice.status)}
                                className="flex items-center gap-2"
                                title={!['needs_review', 'pending_vendor_response', 'pending_internal_response', 'on_hold', 'qa_approval'].includes(activeInvoice.status) ? `This invoice is not in a state that can be approved` : 'Approve this invoice'}
                            >
                                <Check className="h-4 w-4" />
                                Approve
                            </Button>
                        </div>
                    </div>
                    {/* --- END: NEW STATE-AWARE ACTION BUTTONS --- */}
                </div>
                {/* --- END: MODIFIED HEADER SECTION --- */}

                {/* Main content area - this will grow to fill the rest of the space and contain the scrolling columns */}
                <div className="flex-grow min-h-0">
                    <Tabs defaultValue="review" className="h-full flex flex-col">
                        <div className="border-b flex justify-center flex-shrink-0">
                            <TabsList className="bg-transparent p-0 rounded-none">
                                <TabsTrigger value="review" className="text-base font-medium px-6 py-2 border-b-2 border-transparent data-[state=active]:border-purple-600 data-[state=active]:text-purple-600">
                                    Review & Resolve
                                </TabsTrigger>
                                <TabsTrigger value="visualizer" className="text-base font-medium px-6 py-2 border-b-2 border-transparent data-[state=active]:border-purple-600 data-[state=active]:text-purple-600">
                                    Match Visualizer
                                </TabsTrigger>
                                <TabsTrigger value="workflow" className="text-base font-medium px-6 py-2 border-b-2 border-transparent data-[state=active]:border-purple-600 data-[state=active]:text-purple-600">
                                    Workflow & Audit
                                </TabsTrigger>
                                {/* New Deduction Analysis Tab */}
                                <TabsTrigger 
                                    value="deduction" 
                                    disabled={!['qa_approval', 'pending_payment', 'paid'].includes(activeInvoice.status)}
                                    className="text-base font-medium px-6 py-2 border-b-2 border-transparent data-[state=active]:border-purple-600 data-[state=active]:text-purple-600 disabled:text-gray-400 disabled:cursor-not-allowed"
                                >
                                    Deduction Analysis
                                </TabsTrigger>
                            </TabsList>
                        </div>
                        
                        {/* The content of the selected tab - this also needs to fill the height */}
                        <TabsContent value="review" className="flex-grow min-h-0">
                            <ReviewResolveTab 
                                comparisonData={comparisonData} 
                                invoiceDbId={activeInvoice.id} 
                                onDataUpdate={forceDataRefresh} 
                                onApplySuggestion={(action) => { if (action === 'matched' || action === 'rejected') { handleStatusUpdate(action); } }}
                                onActionComplete={handleActionComplete}
                            />
                        </TabsContent>
                        <TabsContent value="visualizer" className="p-4 flex-grow overflow-y-auto">
                            <MatchVisualizerTab matchTrace={comparisonData?.match_trace || []} />
                        </TabsContent>
                        <TabsContent value="workflow" className="flex-grow min-h-0">
                            <WorkflowAuditTab 
                                invoiceDbId={activeInvoice.id} 
                                onActionComplete={handleActionComplete} 
                                comparisonData={comparisonData} 
                            />
                        </TabsContent>
                        {/* New Tab Content */}
                        <TabsContent value="deduction" className="flex-grow min-h-0 overflow-y-auto p-4">
                            {['qa_approval', 'pending_payment', 'paid'].includes(activeInvoice.status) ? (
                                <DeductionAnalysisTab invoiceDbId={activeInvoice.id} />
                            ) : (
                                <div className="text-center text-gray-500 py-10">
                                    Deduction analysis is only available after an invoice has passed all validations.
                                </div>
                            )}
                        </TabsContent>
                    </Tabs>
                </div>

                {/* Hold Modal */}
                <Modal
                    isOpen={isHoldModalOpen}
                    onClose={() => setIsHoldModalOpen(false)}
                    title="Hold Invoice"
                >
                    <div className="space-y-4">
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">
                                Reason for Hold
                            </label>
                            <Textarea
                                value={holdReason}
                                onChange={(e) => setHoldReason(e.target.value)}
                                placeholder="Enter reason for placing this invoice on hold..."
                                className="min-h-[100px]"
                            />
                        </div>
                        <div className="flex justify-end space-x-3">
                            <Button variant="secondary" onClick={() => setIsHoldModalOpen(false)}>
                                Cancel
                            </Button>
                            <Button variant="primary" onClick={handleHoldSubmit} disabled={!holdReason.trim() || isSubmitting}>
                                Place on Hold
                            </Button>
                        </div>
                    </div>
                </Modal>
            </div>
        );
    } else {
        // --- RENDER WORK QUEUE LIST VIEW ---
        return (
            <div className="h-full grid grid-cols-1 lg:grid-cols-10 gap-6">
                <div className="lg:col-span-4 h-full rounded-lg flex flex-col bg-white border">
                    <div className="p-4 border-b">
                        <h3 className="text-lg font-semibold mb-3">Work Queue</h3>
                        <div className="relative">
                            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 h-4 w-4" />
                            <Input
                                type="text"
                                placeholder="Search invoices..."
                                value={searchTerm}
                                onChange={(e) => setSearchTerm(e.target.value)}
                                className="pl-10"
                            />
                        </div>
                    </div>
                    <div className="flex-grow overflow-hidden">
                        <InvoiceList 
                            selectedInvoiceId={null} 
                            onInvoiceSelect={handleInvoiceSelect} 
                            refreshKey={queueRefreshKey} 
                            searchTerm={searchTerm}
                        />
                    </div>
                </div>
                <div className="hidden lg:flex lg:col-span-6 h-full flex-col items-center justify-center text-center text-gray-500 bg-white border rounded-lg">
                    <FileSearch className="w-16 h-16 text-gray-400 mb-4" />
                    <h3 className="text-lg font-semibold text-gray-800">Select an Invoice</h3>
                    <p className="text-gray-600">Select an invoice from the work queue to begin.</p>
                </div>
            </div>
        );
    }
}

export default function ResolutionWorkbenchPage() {
    return (
        <Suspense fallback={<div className="flex h-full w-full items-center justify-center"><Loader2 className="w-10 h-10 animate-spin" /></div>}>
            <WorkbenchContent />
        </Suspense>
    );
} 