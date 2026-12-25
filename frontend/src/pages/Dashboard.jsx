
import {
  Bell,
  AlertTriangle,
  ShieldAlert,
  Activity,
} from "lucide-react";

import UploadAlarm from "../components/UploadAlarm";
import KPICard from "../components/KPICard";
import TrendChart from "../components/TrendChart";
import PriorityChart from "../components/PriorityChart";
import AlarmTable from "../components/AlarmTable";
import NotificationPanel from "../components/NotificationPanel";
import AIRecommendation from "../components/AIRecommendation";
import Footer from "../components/Footer";

import { useDashboard } from "../context/DashboardContext";

function readField(record, names) {
  if (!record || typeof record !== "object") return undefined;

  for (const name of names) {
    const key = Object.keys(record).find(
      (item) => item.toLowerCase() === name.toLowerCase()
    );

    if (key && record[key] !== undefined && record[key] !== null) {
      return record[key];
    }
  }

  return undefined;
}

function isCritical(alarm) {
  const priority = readField(alarm, ["priority", "severity", "alarm_priority"]);
  return String(priority || "").toLowerCase() === "critical";
}

export default function Dashboard() {
  const { dashboard, loading, error } = useDashboard();

  const alarms = Array.isArray(dashboard?.alarms)
    ? dashboard.alarms
    : [];

  const incidents = Array.isArray(dashboard?.incidents)
    ? dashboard.incidents
    : [];

  const backendSummary = dashboard?.summary || {};

  const totalAlarms =
    backendSummary.totalAlarms ?? alarms.length;

  const criticalAlarms =
    backendSummary.critical ??
    alarms.filter(isCritical).length;

  const incidentCount =
    backendSummary.incidents ??
    (Array.isArray(dashboard?.incidents)
      ? incidents.length
      : null);

  const alarmFloods =
    backendSummary.alarmFloods ??
    backendSummary.alarm_floods ??
    null;

  const routing = dashboard?.notification_routing;

  const processingTime =
    backendSummary.processingTime ??
    backendSummary.processing_time;

  return (
    <div className="space-y-6">

      <div>
        <h1 className="text-3xl font-bold">
          SCADA Alarm Intelligence Platform
        </h1>

        <p className="text-gray-500 mt-1">
          Intelligent alarm filtering, correlation, incident management
          and operational decision support.
        </p>
      </div>

      <UploadAlarm />

      {loading && (
        <div className="bg-blue-100 border border-blue-300 rounded-lg p-4 text-blue-800">
          Processing SCADA alarms. Please wait...
        </div>
      )}

      {error && (
        <div className="bg-red-100 border border-red-300 rounded-lg p-4 text-red-700">
          {error}
        </div>
      )}

      {!dashboard && !loading && (
        <div className="bg-gray-50 border rounded-lg p-5 text-gray-600">
          No alarm dataset has been processed yet. Upload a SCADA alarm
          file to populate the dashboard with actual backend results.
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6">

        <KPICard
          title="Total Alarms"
          value={totalAlarms}
          subtitle="Processed alarms"
          color="text-blue-600"
          icon={<Bell className="text-blue-600" />}
        />

        <KPICard
          title="Critical"
          value={criticalAlarms}
          subtitle="Critical-priority alarms"
          color="text-red-700"
          icon={<AlertTriangle className="text-red-700" />}
        />

        <KPICard
          title="Incidents"
          value={incidentCount ?? "—"}
          subtitle="Generated incidents"
          color="text-orange-600"
          icon={<ShieldAlert className="text-orange-600" />}
        />

        <KPICard
          title="Alarm Floods"
          value={alarmFloods ?? "—"}
          subtitle={
            alarmFloods === null
              ? "Not reported by the backend"
              : "Detected flood events"
          }
          color="text-purple-600"
          icon={<Activity className="text-purple-600" />}
        />

      </div>

      <div className="grid xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2">
          <TrendChart />
        </div>

        <PriorityChart />
      </div>

      <div className="grid xl:grid-cols-3 gap-6">

        <div className="bg-white rounded-2xl shadow-md p-6">
          <h2 className="text-xl font-bold mb-5">
            Processing & Routing Status
          </h2>

          <div className="space-y-4">

            <div className="flex justify-between gap-4">
              <span>Backend processing</span>
              <span className={dashboard ? "text-green-600 font-semibold" : "text-gray-500"}>
                {dashboard ? "Completed" : "Awaiting upload"}
              </span>
            </div>

            <div className="flex justify-between gap-4">
              <span>Alarm records</span>
              <span className="font-semibold">{alarms.length}</span>
            </div>

            <div className="flex justify-between gap-4">
              <span>Routing mode</span>
              <span className="font-semibold">
                {routing?.mode ?? "—"}
              </span>
            </div>

            <div className="flex justify-between gap-4">
              <span>Eligible routes</span>
              <span className="font-semibold">
                {routing?.eligible_routes ?? routing?.eligibleRoutes ?? "—"}
              </span>
            </div>

            <div className="flex justify-between gap-4">
              <span>Notifications sent</span>
              <span className="font-semibold">
                {routing?.notifications_sent ?? routing?.notificationsSent ?? "—"}
              </span>
            </div>

            <div className="flex justify-between gap-4">
              <span>Processing time</span>
              <span className="font-semibold">
                {processingTime !== undefined
                  ? `${processingTime} s`
                  : "—"}
              </span>
            </div>

          </div>

          {routing?.mode === "dry_run" && (
            <p className="mt-5 text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-3">
              Dry-run routing is active. Eligible recipients can be evaluated,
              but email notifications are not being sent.
            </p>
          )}
        </div>

        <div className="xl:col-span-2">
          <NotificationPanel />
        </div>

      </div>

      <AlarmTable />

      <AIRecommendation />

      <Footer />

    </div>
  );
}
