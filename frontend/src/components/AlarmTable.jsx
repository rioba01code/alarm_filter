import { useMemo, useState } from 'react';
import { useDashboard } from '../context/DashboardContext';

function getValue(record, names, fallback = '—') {
  if (!record || typeof record !== 'object') return fallback;

  for (const name of names) {
    const key = Object.keys(record).find(
      (item) => item.toLowerCase() === name.toLowerCase(),
    );

    if (
      key &&
      record[key] !== undefined &&
      record[key] !== null &&
      record[key] !== ''
    ) {
      return record[key];
    }
  }

  return fallback;
}

function getPriorityBadge(priority) {
  const level = String(priority).toLowerCase();

  if (level === 'critical') return 'bg-red-100 text-red-700 border-red-200';
  if (level === 'major')
    return 'bg-orange-100 text-orange-700 border-orange-200';
  if (level === 'minor')
    return 'bg-yellow-100 text-yellow-700 border-yellow-200';
  if (level === 'warning') return 'bg-blue-100 text-blue-700 border-blue-200';
  return 'bg-gray-100 text-gray-700 border-gray-200';
}

export default function AlarmTable({ filters }) {
  const { dashboard } = useDashboard();
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const rawAlarms = Array.isArray(dashboard?.alarms)
    ? dashboard.alarms
    : Array.isArray(dashboard?.alarmTable)
      ? dashboard.alarmTable
      : [];

  const search = (filters?.search || '').trim().toLowerCase();
  const priorityFilter = filters?.priority || 'All Priorities';
  const stationFilter = filters?.station || 'All Substations';

  const filteredAlarms = useMemo(() => {
    return rawAlarms.filter((alarm) => {
      const priority = String(
        getValue(alarm, ['Priority', 'priority', 'Severity', 'severity'], ''),
      );
      const station = String(
        getValue(alarm, ['Station', 'station', 'Substation', 'substation'], ''),
      );

      if (
        priorityFilter !== 'All Priorities' &&
        priority.toLowerCase() !== priorityFilter.toLowerCase()
      ) {
        return false;
      }

      if (
        stationFilter !== 'All Substations' &&
        station.toLowerCase() !== stationFilter.toLowerCase()
      ) {
        return false;
      }

      if (search) {
        const searchableText = Object.values(alarm)
          .map((val) => String(val ?? '').toLowerCase())
          .join(' ');

        if (!searchableText.includes(search)) {
          return false;
        }
      }

      return true;
    });
  }, [rawAlarms, search, priorityFilter, stationFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredAlarms.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const paginatedAlarms = filteredAlarms.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize,
  );

  return (
    <div className='bg-white rounded-2xl shadow-md p-6'>
      <div className='flex flex-wrap items-center justify-between gap-4 mb-5'>
        <div>
          <h2 className='text-xl font-bold'>Processed Alarm Records</h2>
          <p className='text-sm text-gray-500'>
            Showing {paginatedAlarms.length} of {filteredAlarms.length} alarms
          </p>
        </div>
      </div>

      {filteredAlarms.length === 0 ? (
        <div className='border border-dashed rounded-xl p-8 text-center text-gray-500'>
          No alarm records to display. Upload a SCADA alarm file to view records
          here.
        </div>
      ) : (
        <>
          <div className='overflow-x-auto'>
            <table className='w-full text-left border-collapse'>
              <thead>
                <tr className='border-b bg-gray-50 text-gray-600 text-sm'>
                  <th className='p-3 font-semibold'>Timestamp</th>
                  <th className='p-3 font-semibold'>Station</th>
                  <th className='p-3 font-semibold'>Equipment / Tag</th>
                  <th className='p-3 font-semibold'>Message / Description</th>
                  <th className='p-3 font-semibold'>Priority</th>
                  <th className='p-3 font-semibold'>Status</th>
                </tr>
              </thead>
              <tbody className='divide-y text-sm'>
                {paginatedAlarms.map((alarm, index) => {
                  const timestamp = getValue(alarm, [
                    'Timestamp',
                    'timestamp',
                    'Time',
                    'time',
                    'Date',
                  ]);
                  const station = getValue(alarm, [
                    'Station',
                    'station',
                    'Substation',
                    'substation',
                  ]);
                  const equipment = getValue(alarm, [
                    'Equipment',
                    'equipment',
                    'Tag',
                    'tag',
                    'Device',
                  ]);
                  const message = getValue(alarm, [
                    'Message',
                    'message',
                    'Description',
                    'description',
                    'Alarm',
                  ]);
                  const priority = getValue(
                    alarm,
                    ['Priority', 'priority', 'Severity', 'severity'],
                    'Unclassified',
                  );
                  const status = getValue(alarm, ['Status', 'status'], 'Open');

                  return (
                    <tr
                      key={alarm.id ?? `${safePage}-${index}`}
                      className='hover:bg-gray-50'
                    >
                      <td className='p-3 whitespace-nowrap text-gray-600'>
                        {timestamp}
                      </td>
                      <td className='p-3 font-medium'>{station}</td>
                      <td className='p-3 font-mono text-xs'>{equipment}</td>
                      <td className='p-3'>{message}</td>
                      <td className='p-3'>
                        <span
                          className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${getPriorityBadge(priority)}`}
                        >
                          {priority}
                        </span>
                      </td>
                      <td className='p-3 text-gray-700'>{status}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className='flex items-center justify-between mt-4 pt-4 border-t text-sm'>
              <span className='text-gray-500'>
                Page {safePage} of {totalPages}
              </span>
              <div className='flex gap-2'>
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={safePage === 1}
                  className='px-3 py-1.5 border rounded-lg disabled:opacity-40 hover:bg-gray-50'
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={safePage === totalPages}
                  className='px-3 py-1.5 border rounded-lg disabled:opacity-40 hover:bg-gray-50'
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}



// below code commented out in favour of above since it causes dashboard page to hang with alarms table empty.

// import { useMemo, useState } from 'react';
// import AlarmTable from "../components/AlarmTable";
// import { useDashboard } from '../context/DashboardContext';

// function getValue(record, names, fallback = '') {
//   if (!record) return fallback;

//   for (const name of names) {
//     const key = Object.keys(record).find(
//       (item) => item.toLowerCase() === name.toLowerCase(),
//     );

//     if (key && record[key] !== undefined && record[key] !== null) {
//       return record[key];
//     }
//   }

//   return fallback;
// }

// function StatCard({ title, value, color }) {
//   return (
//     <div className='bg-white rounded-xl shadow-md p-5'>
//       <p className='text-gray-500 text-sm'>{title}</p>
//       <h2 className={`text-3xl font-bold ${color}`}>{value}</h2>
//     </div>
//   );
// }

// export default function Alarms() {
//   const { dashboard } = useDashboard();

//   const alarms = Array.isArray(dashboard?.alarms)
//     ? dashboard.alarms
//     : Array.isArray(dashboard?.alarmTable)
//       ? dashboard.alarmTable
//       : [];

//   const [search, setSearch] = useState('');
//   const [priority, setPriority] = useState('All Priorities');
//   const [station, setStation] = useState('All Substations');

//   const stations = useMemo(() => {
//     return [
//       ...new Set(
//         alarms
//           .map((alarm) => getValue(alarm, ['Station', 'station']))
//           .filter(Boolean),
//       ),
//     ].sort();
//   }, [alarms]);

//   const priorityCount = (name) =>
//     alarms.filter(
//       (alarm) =>
//         String(
//           getValue(alarm, ['Priority', 'priority', 'Severity', 'severity']),
//         ).toLowerCase() === name.toLowerCase(),
//     ).length;

//   const activeCount = alarms.filter((alarm) => {
//     const status = String(
//       getValue(alarm, ['Status', 'status'], 'Open'),
//     ).toLowerCase();

//     return !status.includes('resolved') && !status.includes('closed');
//   }).length;

//   return (
//     <div className='space-y-6'>
//       <div>
//         <h1 className='text-3xl font-bold'>Processed Alarm Monitoring</h1>

//         <p className='text-gray-500 mt-1'>
//           Search, filter and review alarm records processed from uploaded SCADA
//           historian files.
//         </p>
//       </div>

//       {!dashboard && (
//         <div className='bg-blue-50 border border-blue-200 rounded-lg p-4 text-blue-800'>
//           No dataset loaded. Upload a historian alarm file from the Dashboard to
//           begin monitoring processed records.
//         </div>
//       )}

//       <div className='grid grid-cols-1 md:grid-cols-4 gap-5'>
//         <StatCard
//           title='Total Records'
//           value={alarms.length}
//           color='text-blue-600'
//         />

//         <StatCard
//           title='Active / Open'
//           value={activeCount}
//           color='text-red-600'
//         />

//         <StatCard
//           title='Critical'
//           value={priorityCount('Critical')}
//           color='text-red-700'
//         />

//         <StatCard
//           title='Major'
//           value={priorityCount('Major')}
//           color='text-orange-600'
//         />
//       </div>

//       <div className='grid grid-cols-1 md:grid-cols-3 gap-5'>
//         <StatCard
//           title='Minor'
//           value={priorityCount('Minor')}
//           color='text-yellow-600'
//         />

//         <StatCard
//           title='Warning'
//           value={priorityCount('Warning')}
//           color='text-blue-600'
//         />

//         <StatCard
//           title='Other / Unclassified'
//           value={
//             alarms.length -
//             priorityCount('Critical') -
//             priorityCount('Major') -
//             priorityCount('Minor') -
//             priorityCount('Warning')
//           }
//           color='text-gray-600'
//         />
//       </div>

//       <div className='bg-white rounded-xl shadow-md p-5'>
//         <h2 className='font-bold text-lg mb-4'>Alarm Filters</h2>

//         <div className='grid md:grid-cols-3 gap-4'>
//           <input
//             type='text'
//             value={search}
//             onChange={(event) => setSearch(event.target.value)}
//             placeholder='Search equipment or alarm...'
//             className='border rounded-lg p-3 w-full'
//           />

//           <select
//             value={priority}
//             onChange={(event) => setPriority(event.target.value)}
//             className='border rounded-lg p-3 w-full'
//           >
//             <option>All Priorities</option>
//             <option>Critical</option>
//             <option>Major</option>
//             <option>Minor</option>
//             <option>Warning</option>
//           </select>

//           <select
//             value={station}
//             onChange={(event) => setStation(event.target.value)}
//             className='border rounded-lg p-3 w-full'
//           >
//             <option>All Substations</option>

//             {stations.map((item) => (
//               <option key={item} value={item}>
//                 {item}
//               </option>
//             ))}
//           </select>
//         </div>

//         <button
//           onClick={() => {
//             setSearch('');
//             setPriority('All Priorities');
//             setStation('All Substations');
//           }}
//           className='mt-4 px-5 py-2 border rounded-lg text-gray-700 hover:bg-gray-100'
//         >
//           Clear Filters
//         </button>
//       </div>

//       <AlarmTable
//         filters={{
//           search,
//           priority,
//           station,
//         }}
//       />
//     </div>
//   );
// }
