
import { useMemo, useState } from "react";
import AlarmTable from "../components/AlarmTable";
import { useDashboard } from "../context/DashboardContext";

function getValue(record, names, fallback = "") {
  if (!record) return fallback;

  for (const name of names) {
    const key = Object.keys(record).find(
      (item) => item.toLowerCase() === name.toLowerCase()
    );

    if (
      key &&
      record[key] !== undefined &&
      record[key] !== null
    ) {
      return record[key];
    }
  }

  return fallback;
}

function StatCard({ title, value, color }) {
  return (
    <div className="bg-white rounded-xl shadow-md p-5">
      <p className="text-gray-500 text-sm">{title}</p>
      <h2 className={`text-3xl font-bold ${color}`}>
        {value}
      </h2>
    </div>
  );
}

export default function Alarms() {
  const { dashboard } = useDashboard();

  const alarms = Array.isArray(dashboard?.alarms)
    ? dashboard.alarms
    : Array.isArray(dashboard?.alarmTable)
      ? dashboard.alarmTable
      : [];

  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("All Priorities");
  const [station, setStation] = useState("All Substations");

  const stations = useMemo(() => {
    return [
      ...new Set(
        alarms
          .map((alarm) =>
            getValue(alarm, ["Station", "station"])
          )
          .filter(Boolean)
      ),
    ].sort();
  }, [alarms]);

  const priorityCount = (name) =>
    alarms.filter(
      (alarm) =>
        String(
          getValue(alarm, [
            "Priority",
            "priority",
            "Severity",
            "severity",
          ])
        ).toLowerCase() === name.toLowerCase()
    ).length;

  const activeCount = alarms.filter((alarm) => {
    const status = String(
      getValue(alarm, ["Status", "status"], "Open")
    ).toLowerCase();

    return !status.includes("resolved") && !status.includes("closed");
  }).length;

  return (
    <div className="space-y-6">

      <div>
        <h1 className="text-3xl font-bold">
          Processed Alarm Monitoring
        </h1>

        <p className="text-gray-500 mt-1">
          Search, filter and review alarm records processed from uploaded
          SCADA historian files.
        </p>
      </div>

      {!dashboard && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-blue-800">
          No dataset loaded. Upload a historian alarm file from the Dashboard
          to begin monitoring processed records.
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-4 gap-5">

        <StatCard
          title="Total Records"
          value={alarms.length}
          color="text-blue-600"
        />

        <StatCard
          title="Active / Open"
          value={activeCount}
          color="text-red-600"
        />

        <StatCard
          title="Critical"
          value={priorityCount("Critical")}
          color="text-red-700"
        />

        <StatCard
          title="Major"
          value={priorityCount("Major")}
          color="text-orange-600"
        />

      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">

        <StatCard
          title="Minor"
          value={priorityCount("Minor")}
          color="text-yellow-600"
        />

        <StatCard
          title="Warning"
          value={priorityCount("Warning")}
          color="text-blue-600"
        />

        <StatCard
          title="Other / Unclassified"
          value={
            alarms.length -
            priorityCount("Critical") -
            priorityCount("Major") -
            priorityCount("Minor") -
            priorityCount("Warning")
          }
          color="text-gray-600"
        />

      </div>

      <div className="bg-white rounded-xl shadow-md p-5">

        <h2 className="font-bold text-lg mb-4">
          Alarm Filters
        </h2>

        <div className="grid md:grid-cols-3 gap-4">

          <input
            type="text"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search equipment or alarm..."
            className="border rounded-lg p-3 w-full"
          />

          <select
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
            className="border rounded-lg p-3 w-full"
          >
            <option>All Priorities</option>
            <option>Critical</option>
            <option>Major</option>
            <option>Minor</option>
            <option>Warning</option>
          </select>

          <select
            value={station}
            onChange={(event) => setStation(event.target.value)}
            className="border rounded-lg p-3 w-full"
          >
            <option>All Substations</option>

            {stations.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

        </div>

        <button
          onClick={() => {
            setSearch("");
            setPriority("All Priorities");
            setStation("All Substations");
          }}
          className="mt-4 px-5 py-2 border rounded-lg text-gray-700 hover:bg-gray-100"
        >
          Clear Filters
        </button>

      </div>

      <AlarmTable
        filters={{
          search,
          priority,
          station,
        }}
      />

    </div>
  );
}
