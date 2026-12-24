
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, User, ShieldCheck } from "lucide-react";

export default function Login() {
  const navigate = useNavigate();

  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = (event) => {
    event.preventDefault();

    if (loading) return;

    setError("");

    const validUsername = username.trim() === "admin";
    const validPassword = password === "admin123";

    if (!validUsername || !validPassword) {
      setError("Invalid username or password. Please try again.");
      return;
    }

    setLoading(true);

    navigate("/dashboard", { replace: true });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-900 to-green-700 flex items-center justify-center p-4">

      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-[540px] p-8 sm:p-10">

        {/* Logo */}
        <div className="flex justify-center mb-5">
          <ShieldCheck size={60} className="text-green-700" />
        </div>

        {/* Header */}
        <h1 className="text-3xl font-bold text-center text-green-700">
          SCADA Alarm Platform
        </h1>

        <p className="text-center text-gray-500 mt-2 mb-8">
          Control Centre Login
        </p>

        {/* Login Form */}
        <form onSubmit={handleLogin}>

          {/* Username */}
          <div className="mb-5">
            <label
              htmlFor="username"
              className="font-semibold block"
            >
              Username
            </label>

            <div className="flex items-center border rounded-lg mt-2 focus-within:border-green-700">
              <User
                className="ml-3 text-gray-500"
                size={18}
              />

              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(event) => {
                  setUsername(event.target.value);
                  setError("");
                }}
                className="w-full p-3 outline-none rounded-lg"
                placeholder="Enter username"
                required
              />
            </div>
          </div>

          {/* Password */}
          <div className="mb-5">
            <label
              htmlFor="password"
              className="font-semibold block"
            >
              Password
            </label>

            <div className="flex items-center border rounded-lg mt-2 focus-within:border-green-700">
              <Lock
                className="ml-3 text-gray-500"
                size={18}
              />

              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value);
                  setError("");
                }}
                className="w-full p-3 outline-none rounded-lg"
                placeholder="Enter password"
                required
              />
            </div>
          </div>

          {/* Error Message */}
          {error && (
            <div
              role="alert"
              className="bg-red-100 border border-red-300 text-red-700 rounded-lg p-3 mb-5 text-sm"
            >
              {error}
            </div>
          )}

          {/* Login Button */}
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-green-700 hover:bg-green-800 disabled:bg-green-500 text-white p-3 rounded-lg font-semibold transition cursor-pointer disabled:cursor-not-allowed"
          >
            {loading ? "Signing in..." : "Login"}
          </button>

        </form>

        {/* Demo Credentials */}
        <div className="mt-8 border-t pt-5 text-sm text-gray-500">

          <p className="font-semibold mb-2">
            Demo Credentials
          </p>

          <p>
            Username: <b>admin</b>
          </p>

          <p>
            Password: <b>admin123</b>
          </p>

          <p className="mt-3 text-xs text-amber-700">
            Demonstration access only. Production authentication
            must be implemented before operational deployment.
          </p>

        </div>

      </div>

    </div>
  );
}
