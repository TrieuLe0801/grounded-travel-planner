import { ArrowDown, ArrowLeft, ArrowUp, CalendarDays, Plus, Split, Trash2 } from "lucide-react";
import type { Language } from "./i18n";

export type RouteStop = { location: string; days: number };

export const routeText = {
  vi: {
    edit: "Thêm nhiều điểm đến",
    review: "Xem phân bổ ngày",
    newAllocation: "Tạo lịch trình với phân bổ mới",
    replace: "Tạo lịch trình mới? Lịch hiện tại chỉ được thay khi lịch mới vượt qua kiểm tra.",
    title: "Xác nhận tuyến và số ngày",
    allocated: "Đã phân bổ",
    tripDays: "Tổng số ngày",
    hint: "Giữ nguyên vùng hoặc quốc gia trong cùng một ô, ví dụ: Paris, France.",
    add: "Thêm điểm đến",
    distribute: "Chia đều lại",
    back: "Quay lại nhập nhanh",
    location: "Điểm đến",
    days: "Số ngày",
    up: "Lên",
    down: "Xuống",
    remove: "Bỏ",
    invalidDays: "Mỗi điểm đến cần ít nhất một ngày.",
    overTotal: (total: number, days: number) => `Đã chia ${total} ngày, vượt tổng ${days} ngày. Hãy tăng tổng ngày hoặc giảm số ngày ở các điểm đến.`,
    underTotal: (total: number, days: number) => `Mới chia ${total}/${days} ngày. Hãy chia các ngày còn lại hoặc giảm tổng số ngày.`,
    overCap: (total: number, cap: number) => `Đã chia ${total} ngày, vượt giới hạn ${cap} ngày mỗi chuyến. Hãy giảm số ngày ở các điểm đến.`,
    names: "Nhập ít nhất hai điểm đến khác nhau. Tổng tên tuyến không được vượt 160 ký tự.",
    transfer: "Chuyển thành phố · giờ và phương tiện chưa xác minh",
    fixed: "Tour này đã xác nhận số ngày theo thành phố. Để đổi phân bổ, hãy tạo tour mới.",
  },
  en: {
    edit: "Add multiple destinations",
    review: "Review day allocation",
    newAllocation: "Create itinerary with a new allocation",
    replace: "Create a new itinerary? The current one stays until the new one passes validation.",
    title: "Confirm route and days",
    allocated: "Days allocated",
    tripDays: "Total trip days",
    hint: "Keep a region or country in the same field, for example: Paris, France.",
    add: "Add destination",
    distribute: "Split days evenly",
    back: "Back to quick entry",
    location: "Destination",
    days: "Days",
    up: "Up",
    down: "Down",
    remove: "Remove",
    invalidDays: "Give each destination at least one day.",
    overTotal: (total: number, days: number) => `You’ve allocated ${total} days for a ${days}-day trip. Increase the trip length or reduce the days at each destination.`,
    underTotal: (total: number, days: number) => `You’ve allocated ${total} of ${days} days. Allocate the remaining days or shorten the trip.`,
    overCap: (total: number, cap: number) => `You’ve allocated ${total} days, exceeding the ${cap}-day trip limit. Reduce the days at your destinations.`,
    names: "Enter at least two distinct destinations. Keep the route name within 160 characters.",
    transfer: "City transfer · time and transport unverified",
    fixed: "This itinerary has confirmed days per city. Start a new itinerary to change the allocation.",
  },
};

export const cleanLocation = (value: string) => value.trim().replace(/\s+/g, " ");
export const routeDestination = (stops: RouteStop[]) =>
  stops.map(({ location }) => cleanLocation(location)).join(" → ");

export function quickRoute(value: string): string[] {
  const explicit = value.split(/[;/→]|->|\s+[-–—]\s+/).map(cleanLocation).filter(Boolean);
  if (explicit.length > 1) return explicit;
  const commas = value.split(",").map(cleanLocation).filter(Boolean);
  return commas.length >= 3 ? commas : [];
}

export const evenRoute = (locations: string[], days: number): RouteStop[] =>
  locations.map((location, index) => ({
    location,
    days: Math.max(1, Math.floor(days / locations.length) + (index < days % locations.length ? 1 : 0)),
  }));

export const allocatedDays = (stops: RouteStop[]) =>
  stops.reduce((total, stop) => total + stop.days, 0);

export function routeDaysWarning(stops: RouteStop[], days: number, cap: number, language: Language) {
  const labels = routeText[language];
  const total = allocatedDays(stops);
  if (stops.some((stop) => !Number.isInteger(stop.days) || stop.days < 1)) return labels.invalidDays;
  if (total > cap) return labels.overCap(total, cap);
  if (total > days) return labels.overTotal(total, days);
  if (total < days) return labels.underTotal(total, days);
  return "";
}

export function invalidRouteNames(stops: RouteStop[]) {
  const names = stops.map(({ location }) => cleanLocation(location));
  const keys = names.map((name) => name.toLowerCase().replaceAll("đ", "d")
    .normalize("NFKD").replace(/\p{M}/gu, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim());
  return stops.length < 2 || keys.some((key) => !key) ||
    new Set(keys).size !== keys.length || [...routeDestination(stops)].length > 160;
}

function dateRangeLabel(startDate: string, offset: number, days: number, language: Language) {
  const first = new Date(startDate + "T00:00:00Z");
  if (!Number.isFinite(first.getTime())) return "";
  first.setUTCDate(first.getUTCDate() + offset);
  const last = new Date(first);
  last.setUTCDate(last.getUTCDate() + days - 1);
  const format = new Intl.DateTimeFormat(language === "vi" ? "vi-VN" : "en-GB", {
    day: "numeric", month: "short", timeZone: "UTC",
  });
  if (days === 1) return format.format(first);
  return typeof format.formatRange === "function"
    ? format.formatRange(first, last)
    : `${format.format(first)} – ${format.format(last)}`;
}

export function RouteAllocation({
  stops, days, cap, startDate, language, busy, onChange, onBack,
}: {
  stops: RouteStop[]; days: number; cap: number; startDate: string;
  language: Language; busy: boolean; onChange: (value: RouteStop[]) => void;
  onBack: () => void;
}) {
  const labels = routeText[language];
  const total = allocatedDays(stops);
  const invalidNames = invalidRouteNames(stops);
  const action = "inline-flex min-h-11 items-center justify-center gap-1.5 rounded-lg px-2.5 font-semibold disabled:opacity-50";
  const iconAction = "inline-flex size-11 shrink-0 items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-800 hover:bg-blue-50 disabled:opacity-45";
  const input = "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 text-base";
  const move = (index: number, delta: number) => {
    const updated = [...stops];
    const other = index + delta;
    [updated[index], updated[other]] = [updated[other], updated[index]];
    onChange(updated);
  };
  return (
    <fieldset disabled={busy} className="min-w-0 space-y-3 rounded-2xl border border-blue-200 px-3 pb-3 pt-2 sm:px-4 sm:pb-4">
      <legend className="px-1.5 font-heading text-base font-semibold text-slate-900">{labels.title}</legend>
      <p className="text-sm text-slate-600">{labels.hint}</p>
      <ol className="space-y-2.5">
        {stops.map((stop, index) => {
          const offset = stops.slice(0, index).reduce((sum, item) => sum + item.days, 0);
          const dateRange = total === days && dateRangeLabel(startDate, offset, stop.days, language);
          return (
            <li key={index} className="min-w-0 space-y-2.5 rounded-xl border border-blue-100 bg-blue-50/40 px-2.5 py-2.5 sm:px-3">
              <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_4.5rem] gap-x-2.5 sm:grid-cols-[minmax(0,1fr)_5.5rem]">
                <label className="min-w-0 text-sm font-semibold text-slate-700">
                  <span className="flex min-h-6 items-center gap-1.5">
                    <span aria-hidden="true" className="inline-flex min-w-6 items-center justify-center rounded-md bg-blue-100 px-1 text-xs font-bold tabular-nums text-blue-800">{String(index + 1).padStart(2, "0")}</span>
                    {labels.location}
                  </span>
                  <input aria-label={`${labels.location} ${index + 1}`} value={stop.location} maxLength={160} className={input}
                    onChange={(event) => onChange(stops.map((item, i) => i === index ? { ...item, location: event.target.value } : item))} />
                </label>
                <label className="text-sm font-semibold text-slate-700">
                  <span className="flex min-h-6 items-center">{labels.days}</span>
                  <select aria-label={`${labels.days} ${index + 1}`} value={stop.days} className={input}
                    onChange={(event) => onChange(stops.map((item, i) => i === index ? { ...item, days: Number(event.target.value) } : item))}>
                    {Array.from({ length: cap }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
                  </select>
                </label>
              </div>
              <div className="flex min-w-0 flex-wrap items-center justify-end gap-x-2 gap-y-1">
                {dateRange && (
                  <span className="mr-auto inline-flex max-w-full items-center gap-1.5 text-sm leading-tight text-slate-600">
                    <CalendarDays size={15} className="shrink-0" aria-hidden="true" />
                    <span>{dateRange}</span>
                  </span>
                )}
                <div className="ml-auto flex shrink-0 items-center gap-1">
                  <button type="button" className={iconAction} aria-label={`${labels.up} ${index + 1}`} title={labels.up} disabled={index === 0} onClick={() => move(index, -1)}><ArrowUp size={17} aria-hidden="true" /></button>
                  <button type="button" className={iconAction} aria-label={`${labels.down} ${index + 1}`} title={labels.down} disabled={index === stops.length - 1} onClick={() => move(index, 1)}><ArrowDown size={17} aria-hidden="true" /></button>
                  <button type="button" className={iconAction} aria-label={`${labels.remove} ${index + 1}`} title={labels.remove} disabled={stops.length <= 2} onClick={() => onChange(stops.filter((_, i) => i !== index))}><Trash2 size={16} aria-hidden="true" /></button>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
      <div className="border-t border-blue-100 pt-2.5">
        <div aria-live="polite" className="flex flex-wrap items-center justify-between gap-1.5 rounded-lg bg-blue-50 px-3 py-2 text-sm">
          <span className="font-medium text-slate-700">{labels.allocated}</span>
          <span className={`rounded-md px-2 py-0.5 font-bold tabular-nums ${total === days ? "bg-white text-blue-800" : "bg-amber-100 text-amber-950"}`}>{total}/{days} {language === "vi" ? "ngày" : "days"}</span>
        </div>
        {invalidNames && <p aria-live="polite" className="mt-2 text-sm font-medium text-amber-900">{labels.names}</p>}
        <div className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-sm">
          <button type="button" className={`${action} border border-blue-200 bg-blue-50 text-blue-800 hover:bg-blue-100`} disabled={stops.length >= cap} onClick={() => onChange([...stops, { location: "", days: 1 }])}><Plus size={16} aria-hidden="true" />{labels.add}</button>
          <button type="button" className={`${action} text-slate-700 hover:bg-blue-50`} disabled={days < stops.length} onClick={() => onChange(evenRoute(stops.map((stop) => stop.location), days))}><Split size={15} aria-hidden="true" />{labels.distribute}</button>
          <button type="button" className={`${action} text-slate-700 hover:bg-blue-50`} onClick={onBack}><ArrowLeft size={16} aria-hidden="true" />{labels.back}</button>
        </div>
      </div>
    </fieldset>
  );
}
