"use client";
import { useEffect, useState, useCallback } from 'react';
// --- USE UNIFIED DASHBOARD DATA FUNCTION ---
import { getDashboardData, getAllUsers, type DateRange, type DashboardData, type UserWithVendors } from '@/lib/api';
import { subDays, format } from 'date-fns';
import { useAppContext } from '@/lib/AppContext';
import { Loader2 } from 'lucide-react';
import { DateRangePicker } from '@/components/ui/DateRangePicker';
import { StaggeredFadeIn, FadeInItem } from '@/components/dashboard/StaggeredFadeIn';
import toast from 'react-hot-toast';

// --- IMPORT ALL THE DASHBOARD COMPONENTS ---
import { MyPerformanceCard } from '@/components/dashboard/MyPerformanceCard';
import { MyRecentActivity } from '@/components/dashboard/MyRecentActivity';
import { WelcomeGuide } from '@/components/dashboard/WelcomeGuide';
import { ExceptionChart } from '@/components/dashboard/ExceptionChart';
import { TeamPerformanceLeaderboard } from '@/components/dashboard/TeamPerformanceLeaderboard';
import { WorkflowBottleneckChart } from '@/components/dashboard/WorkflowBottleneckChart';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import CountUp from 'react-countup';
import { Zap, Clock, AlertCircle, DollarSign, Users } from 'lucide-react';

// --- A DEDICATED KPI CARD COMPONENT ---
const KpiCard = ({ title, value, icon: Icon, isCurrency = false, unit = '' }: { title: string, value: number, icon: React.ElementType, isCurrency?: boolean, unit?: string }) => (
    <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium text-gray-500">{title}</CardTitle>
            <Icon className="h-4 w-4 text-gray-700" />
        </CardHeader>
        <CardContent>
            <div className="text-3xl font-bold">
                <CountUp 
                    start={0} 
                    end={value} 
                    duration={2} 
                    separator="," 
                    decimals={isCurrency || !Number.isInteger(value) ? 2 : 0}
                    prefix={isCurrency ? '₹' : ''}
                    suffix={unit}
                />
            </div>
        </CardContent>
    </Card>
);

// --- ADMIN DASHBOARD COMPONENT ---
const AdminDashboard = ({ data }: { data: DashboardData }) => {
    // Extract data with proper fallbacks
    const operationalMetrics = data.operational_metrics || { total_processed: 0, exception_rate: 0 };
    const financialHealth = data.financial_health || { total_payable_value: 0, days_payable_outstanding: 0 };
    
    // Use the correctly calculated exception breakdown data from backend
    const exceptionBreakdown = data.exception_breakdown || [];
    
    return (
        <>
            <FadeInItem>
                <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                    <KpiCard title="Total Processed" value={operationalMetrics.total_processed} icon={Zap} />
                    <KpiCard title="Exception Rate" value={operationalMetrics.exception_rate} icon={AlertCircle} unit="%" />
                    <KpiCard title="Total Payable" value={financialHealth.total_payable_value} icon={DollarSign} isCurrency={true} />
                    <KpiCard title="DPO" value={financialHealth.days_payable_outstanding} icon={Clock} unit=" days" />
                </div>
            </FadeInItem>
            
            <FadeInItem>
                <div className="grid gap-6 lg:grid-cols-2">
                    <ExceptionChart data={exceptionBreakdown} />
                    <TeamPerformanceLeaderboard data={data.team_performance || []} />
                </div>
            </FadeInItem>

            {data.workflow_bottlenecks && Object.keys(data.workflow_bottlenecks).length > 0 && (
                <FadeInItem>
                    <WorkflowBottleneckChart data={data.workflow_bottlenecks} />
                </FadeInItem>
            )}
        </>
    );
};

// --- PROCESSOR DASHBOARD COMPONENT ---
const ProcessorDashboard = ({ data }: { data: DashboardData }) => {
    return (
        <>
            <FadeInItem>
                <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                    {data.my_performance && (
                        <>
                            <KpiCard title="My Invoices Processed" value={data.my_performance.invoices_processed} icon={Zap} />
                            <KpiCard title="Team Average" value={data.my_performance.team_average_processed} icon={Users} />
                        </>
                    )}
                    {data.personal_queue && (
                        <>
                            <KpiCard title="Needs Review" value={data.personal_queue.needs_review} icon={AlertCircle} />
                            <KpiCard title="On Hold" value={data.personal_queue.on_hold} icon={Clock} />
                        </>
                    )}
                </div>
            </FadeInItem>
            
            <FadeInItem>
                <div className="grid gap-6 lg:grid-cols-2">
                    {data.my_performance && (
                        <MyPerformanceCard data={data.my_performance} />
                    )}
                    {data.recent_activity && (
                        <MyRecentActivity activities={data.recent_activity} />
                    )}
                </div>
            </FadeInItem>
        </>
    );
};

export default function DashboardPage() {
    const [dateRange, setDateRange] = useState<DateRange>({ from: format(subDays(new Date(), 30), 'yyyy-MM-dd'), to: format(new Date(), 'yyyy-MM-dd') });
    const [isLoading, setIsLoading] = useState(true);
    const { currentUser } = useAppContext();

    // --- STATE FOR UNIFIED DASHBOARD DATA ---
    const [dashboardData, setDashboardData] = useState<DashboardData | null>(null);
    const [allProcessors, setAllProcessors] = useState<UserWithVendors[]>([]);
    const [viewingUserId, setViewingUserId] = useState<number | 'team'>('team');

    // --- UNIFIED DATA FETCHING LOGIC ---
    const fetchData = useCallback(() => {
        if (!currentUser) return;
        setIsLoading(true);

        Promise.all([
            getDashboardData(dateRange),
            // Fetch users only if admin
            currentUser.role.name === 'admin' ? getAllUsers() : Promise.resolve([])
        ]).then(([dashboardData, usersData]) => {
            setDashboardData(dashboardData);
            if (usersData) {
                setAllProcessors(usersData.filter(u => u.role.name === 'ap_processor'));
            }
        }).catch(error => {
            console.error("Failed to load dashboard data:", error);
            toast.error("Could not load dashboard data.");
        }).finally(() => {
            setIsLoading(false);
        });
    }, [dateRange, currentUser]);

    useEffect(() => {
        fetchData();
    }, [fetchData]);

    // Set default view based on role
    useEffect(() => {
        if (currentUser) {
            setViewingUserId(currentUser.role.name === 'admin' ? 'team' : currentUser.id);
        }
    }, [currentUser]);

    if (isLoading || !dashboardData) {
        return <div className="p-4 flex items-center justify-center h-full"><Loader2 className="w-8 h-8 animate-spin" /></div>;
    }

    // Check if user is new based on performance data
    const isNewUser = currentUser?.role.name === 'ap_processor' && 
                     (!dashboardData.my_performance || dashboardData.my_performance.invoices_processed === 0);

    const renderDashboard = () => {
        if (isNewUser) {
            return <WelcomeGuide />;
        }

        if (currentUser?.role.name === 'admin') {
            return <AdminDashboard data={dashboardData} />;
        } else {
            return <ProcessorDashboard data={dashboardData} />;
        }
    };

    return (
        <StaggeredFadeIn>
            <div className="space-y-6">
                <div className="flex justify-between items-center">
                    {/* --- PERSONALIZATION DROPDOWN --- */}
                    <div className="flex items-center gap-4">
                        {currentUser?.role.name === 'admin' ? (
                            <div className="flex items-center gap-2">
                                <label htmlFor="view-select" className="text-sm font-medium text-gray-700">Viewing Dashboard For:</label>
                                <select
                                    id="view-select"
                                    value={viewingUserId}
                                    onChange={e => setViewingUserId(e.target.value === 'team' ? 'team' : Number(e.target.value))}
                                    className="h-10 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-primary"
                                >
                                    <option value="team">Entire Team</option>
                                    {allProcessors.map(p => (
                                        <option key={p.id} value={p.id}>{p.full_name || p.email}</option>
                                    ))}
                                </select>
                            </div>
                        ) : (
                             <h1 className="text-2xl font-bold">My Workspace</h1>
                        )}
                    </div>
                    <DateRangePicker value={dateRange} onValueChange={setDateRange} />
                </div>
                
                {renderDashboard()}
            </div>
        </StaggeredFadeIn>
    );
} 