interface PaginationProps {
  currentPage: number;
  totalCount: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

/**
 * A simple numeric pagination component with Previous and Next controls.
 * Automatically calculates total pages and renders clickable page numbers.
 *
 * @param currentPage - The current active page number.
 * @param totalCount - Total number of items across all pages.
 * @param pageSize - Number of items displayed per page.
 * @param onPageChange - Callback triggered when a new page is selected.
 */
export function Pagination({
  currentPage,
  totalCount,
  pageSize,
  onPageChange,
}: PaginationProps) {
  const totalPages = Math.ceil(totalCount / pageSize);

  if (totalPages <= 1) return null;

  const pageButton = (p: number, active: boolean) => (
    <button
      key={p}
      type="button"
      onClick={() => onPageChange(p)}
      aria-current={active ? "page" : undefined}
      className={`w-10 h-10 rounded-xl font-bold transition-all hover:scale-110 active:scale-95 cursor-pointer flex items-center justify-center ${
        active
          ? "bg-brand-200/50 text-brand-400"
          : "text-gray-700 hover:bg-brand-200/50 hover:text-brand-400"
      }`}
    >
      {p}
    </button>
  );

  const controlButton = (
    label: string,
    onClick: () => void,
    disabled: boolean,
  ) => (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      className={`h-10 rounded-xl font-bold transition-all cursor-pointer flex items-center justify-center px-3 text-gray-700 ${
        disabled
          ? "opacity-40 cursor-not-allowed"
          : "hover:bg-brand-200/50 hover:text-brand-400"
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className="flex items-center justify-center gap-3 mt-8 pb-10">
      {controlButton(
        "Prev",
        () => onPageChange(currentPage - 1),
        currentPage <= 1,
      )}
      {Array.from({ length: totalPages }, (_, i) => i + 1).map((p) =>
        pageButton(p, p === currentPage),
      )}
      {controlButton(
        "Next",
        () => onPageChange(currentPage + 1),
        currentPage >= totalPages,
      )}
    </div>
  );
}
