export function Profile() {
  return (
    <main className="max-w-2xl w-full mx-auto px-6 pb-16 flex flex-col gap-6">
      <div>
        <h2 className="text-xs font-bold uppercase tracking-wider text-brand-400">
          ACCOUNT
        </h2>
        <h1 className="text-3xl font-bold text-brand-600">Admin Profile</h1>
        <p className="text-gray-700 mt-1">Your account information.</p>
      </div>

      <div className="bg-white rounded-xl shadow border border-brand-200/50 p-8 flex flex-col md:flex-row items-center gap-8">
        <div className="w-20 h-20 rounded-full bg-brand-400/10 flex items-center justify-center text-brand-400 text-4xl font-bold">
          A
        </div>
        <div>
          <h2 className="text-2xl font-bold text-brand-600 mb-1">
            Admin User
          </h2>
          <p className="text-gray-700 mb-3">admin@example.com</p>
          <span className="text-xs font-bold uppercase tracking-wider bg-brand-400/10 text-brand-400 px-3 py-1 rounded-full">
            Administrator
          </span>
        </div>
      </div>
    </main>
  );
}
