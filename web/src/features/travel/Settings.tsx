export function SettingsPage() {
  return (
    <main className="max-w-2xl w-full mx-auto px-6 pb-16 flex flex-col gap-6">
      <div>
        <h2 className="text-xs font-bold uppercase tracking-wider text-brand-400">
          PREFERENCES
        </h2>
        <h1 className="text-3xl font-bold text-brand-600">Settings</h1>
        <p className="text-gray-700 mt-1">
          Manage your admin workspace preferences.
        </p>
      </div>

      <div className="bg-white rounded-xl shadow border border-brand-200/50 p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-lg font-bold text-brand-600">Notifications</h3>
            <p className="text-sm text-gray-600">
              Receive updates about completed schedules and jobs.
            </p>
          </div>
          <input
            type="checkbox"
            defaultChecked
            className="w-5 h-5 rounded border-brand-200 text-brand-400 focus:ring-brand-400"
          />
        </div>

        <div className="flex items-center justify-between pt-4 border-t border-brand-100/50">
          <div>
            <h3 className="text-lg font-bold text-brand-600">Compact tables</h3>
            <p className="text-sm text-gray-600">
              Use denser rows when reviewing large datasets.
            </p>
          </div>
          <input
            type="checkbox"
            defaultChecked
            className="w-5 h-5 rounded border-brand-200 text-brand-400 focus:ring-brand-400"
          />
        </div>
      </div>
    </main>
  );
}
