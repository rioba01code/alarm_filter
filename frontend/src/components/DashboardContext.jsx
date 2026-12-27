// import {
//     createContext,
//     useContext,
//     useState
// } from "react";

// const DashboardContext = createContext();

// export function DashboardProvider({children}) {

//     const [dashboard,setDashboard] = useState(null);

//     const [loading,setLoading] = useState(false);

//     const [error,setError] = useState(null);

//     const updateDashboard = (data)=>{

//         setDashboard(data);

//     };

//     return (

//         <DashboardContext.Provider

//             value={{

//                 dashboard,

//                 loading,

//                 error,

//                 setLoading,

//                 setError,

//                 updateDashboard

//             }}

//         >

//             {children}

//         </DashboardContext.Provider>

//     );

// }

// export function useDashboard(){

//     return useContext(DashboardContext);

// }

// trial dashboard
// import {
//   createContext,
//   useCallback,
//   useContext,
//   useEffect,
//   useRef,
//   useState,
// } from 'react';

// import { getLatestDashboard } from '../api/alarmApi';
// const DashboardContext = createContext();

// const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// const SYNC_INTERVAL_MS = 3000;

// export function DashboardProvider({ children }) {
//   const [dashboard, setDashboard] = useState(null);
//   const [loading, setLoading] = useState(false);
//   const [error, setError] = useState(null);

//   const lastSignatureRef = useRef(null);

//   const updateDashboard = useCallback((data) => {
//     setDashboard(data);
//     if (data) {
//       lastSignatureRef.current = JSON.stringify(data);
//     }
//   }, []);

//   const fetchLatestDashboard = useCallback(async (isInitial = false) => {
//     if (isInitial) {
//       setLoading(true);
//     }

//     try {
//       const latestData = await getLatestDashboard();

//       if (latestData) {
//         const nextSignature = JSON.stringify(latestData);
//         if (nextSignature !== lastSignatureRef.current) {
//           lastSignatureRef.current = nextSignature;
//           setDashboard(latestData);
//         }
//       }

//       setError(null);
//     } catch (err) {
//       // Only surface connection errors if no dashboard data is loaded yet
//       if (isInitial) {
//         setError(err.message || 'Unable to connect to SCADA backend.');
//       }
//     } finally {
//       if (isInitial) {
//         setLoading(false);
//       }
//     }
//   }, []);

//   useEffect(() => {
//     let isMounted = true;

//     const runInitialFetch = async () => {
//       if (isMounted) {
//         await fetchLatestDashboard(true);
//       }
//     };

//     runInitialFetch();

//     const intervalId = setInterval(() => {
//       if (isMounted) {
//         fetchLatestDashboard(false);
//       }
//     }, SYNC_INTERVAL_MS);

//     return () => {
//       isMounted = false;
//       clearInterval(intervalId);
//     };
//   }, [fetchLatestDashboard]);

//   return (
//     <DashboardContext.Provider
//       value={{
//         dashboard,
//         loading,
//         error,
//         setLoading,
//         setError,
//         updateDashboard,
//         refreshDashboard: () => fetchLatestDashboard(true),
//       }}
//     >
//       {children}
//     </DashboardContext.Provider>
//   );
// }

// export function useDashboard() {
//   return useContext(DashboardContext);
// }
