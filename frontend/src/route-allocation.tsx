import type { Language } from "./i18n";

export type RouteStop = { location: string; days: number };

export const routeText = {
  vi: {
    edit: "Thêm nhiều điểm đến",
    review: "Xem phân bổ ngày",
    newAllocation: "Tạo lịch trình với phân bổ mới",
    replace: "Tạo lịch trình mới? Lịch hiện tại chỉ được thay khi lịch mới vượt qua kiểm tra.",
    title: "Xác nhận tuyến và số ngày",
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

function dayLabel(startDate: string, offset: number, language: Language) {
  const date = new Date(startDate + "T00:00:00Z");
  if (!Number.isFinite(date.getTime())) return "";
  date.setUTCDate(date.getUTCDate() + offset);
  return new Intl.DateTimeFormat(language === "vi" ? "vi-VN" : "en-GB", {
    day: "numeric", month: "short", timeZone: "UTC",
  }).format(date);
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
  const controls = "min-h-11 rounded-lg border border-slate-300 bg-white px-2 text-slate-800 hover:bg-blue-50 disabled:opacity-50";
  const move = (index: number, delta: number) => {
    const updated = [...stops];
    const other = index + delta;
    [updated[index], updated[other]] = [updated[other], updated[index]];
    onChange(updated);
  };
  return (
    <fieldset disabled={busy} className="min-w-0 space-y-3 rounded-xl border border-slate-300 p-3">
      <legend className="px-1 font-semibold">{labels.title}</legend>
      <p className="text-sm text-slate-600">{labels.hint}</p>
      <ol className="space-y-3">
        {stops.map((stop, index) => {
          const offset = stops.slice(0, index).reduce((sum, item) => sum + item.days, 0);
          const first = dayLabel(startDate, offset, language);
          const last = dayLabel(startDate, offset + stop.days - 1, language);
          return (
            <li key={index} className="min-w-0 space-y-2">
              <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_5rem] items-end gap-2">
                <label className="min-w-0 text-sm">{labels.location} {index + 1}
                  <input value={stop.location} maxLength={160} className="mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-base"
                    onChange={(event) => onChange(stops.map((item, i) => i === index ? { ...item, location: event.target.value } : item))} />
                </label>
                <label className="text-sm">{labels.days}
                  <select aria-label={`${labels.days} ${index + 1}`} value={stop.days} className="mt-1 block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2"
                    onChange={(event) => onChange(stops.map((item, i) => i === index ? { ...item, days: Number(event.target.value) } : item))}>
                    {Array.from({ length: cap }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
                  </select>
                </label>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <button type="button" className={controls} aria-label={`${labels.up} ${index + 1}`} disabled={index === 0} onClick={() => move(index, -1)}>{labels.up}</button>
                <button type="button" className={controls} aria-label={`${labels.down} ${index + 1}`} disabled={index === stops.length - 1} onClick={() => move(index, 1)}>{labels.down}</button>
                <button type="button" className={controls} aria-label={`${labels.remove} ${index + 1}`} disabled={stops.length <= 2} onClick={() => onChange(stops.filter((_, i) => i !== index))}>{labels.remove}</button>
                {first && total === days && <span>{first}{last !== first && ` – ${last}`}</span>}
              </div>
            </li>
          );
        })}
      </ol>
      <p aria-live="polite" className="text-sm font-semibold">{total}/{days} {language === "vi" ? "ngày" : "days"}{invalidNames && ` · ${labels.names}`}</p>
      <div className="flex flex-wrap gap-2 text-sm">
        <button type="button" className={controls} disabled={stops.length >= cap} onClick={() => onChange([...stops, { location: "", days: 1 }])}>{labels.add}</button>
        <button type="button" className={controls} disabled={days < stops.length} onClick={() => onChange(evenRoute(stops.map((stop) => stop.location), days))}>{labels.distribute}</button>
        <button type="button" className={controls} onClick={onBack}>{labels.back}</button>
      </div>
    </fieldset>
  );
}
