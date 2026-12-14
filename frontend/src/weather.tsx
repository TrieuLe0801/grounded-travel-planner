import { useEffect, useState } from "react";
import { CloudSun } from "lucide-react";
import { text, type Language, type TextMessageKey } from "./i18n";

type WeatherDay =
  | { status: "past" | "too_far" | "unavailable" | "unresolved" }
  | {
      status: "forecast";
      code: number | null;
      low_c: number | null;
      high_c: number | null;
      rain_max: number | null;
    };

type WeatherReport = {
  status: "ok" | "disabled" | "unavailable" | "unresolved";
  location?: string;
  days: Record<string, WeatherDay>;
  places_by_date?: Record<string, { location: string; forecast: WeatherDay }[]>;
};

export function useWeather(planId: string | undefined, revision: number) {
  const key = planId ? `${planId}:${revision}` : "";
  const [loaded, setLoaded] = useState<{ key: string; report: WeatherReport }>();
  useEffect(() => {
    if (!planId) return;
    const controller = new AbortController();
    const query = new URLSearchParams({ plan_id: planId, revision: String(revision) });
    void fetch(`/api/weather?${query}`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Forecast unavailable");
        const report: WeatherReport = await response.json();
        if (!controller.signal.aborted) setLoaded({ key, report });
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setLoaded({ key, report: { status: "unavailable", days: {} } });
        }
      });
    return () => controller.abort();
  }, [key, planId, revision]);

  return loaded?.key === key ? loaded.report : undefined;
}

function condition(code: number | null): TextMessageKey | undefined {
  if (code === 0) return "weatherClear";
  if (code === 1 || code === 2 || code === 3) return "weatherCloud";
  if (code === 45 || code === 48) return "weatherFog";
  if (code !== null && [51, 53, 55, 56, 57].includes(code)) return "weatherDrizzle";
  if (code !== null && [61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return "weatherRainy";
  if (code !== null && [71, 73, 75, 77, 85, 86].includes(code)) return "weatherSnow";
  if (code !== null && [95, 96, 99].includes(code)) return "weatherStorm";
  return undefined;
}

export function DayWeather({ report, date, language, firstDay }: {
  report: WeatherReport;
  date: string;
  language: Language;
  firstDay: boolean;
}) {
  if (report.status === "disabled" || (report.status !== "ok" && !firstDay)) return null;
  const locations = report.places_by_date?.[date];
  if (locations?.length) {
    return (
      <>
        {locations.map(({ location, forecast }, index) => (
          <DayWeather
            key={`${location}-${index}`}
            report={{ status: "ok", location, days: { [date]: forecast } }}
            date={date}
            language={language}
            firstDay={firstDay}
          />
        ))}
      </>
    );
  }
  const labels = text(language);
  const forecast = report.days[date];
  const fallback =
    (report.status === "unresolved" || forecast?.status === "unresolved")
      ? labels.weatherUnresolved
      : forecast?.status === "past"
        ? labels.weatherPast
        : forecast?.status === "too_far"
          ? labels.weatherTooFar
          : labels.weatherUnknown;
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: 0 });
  const conditionKey = forecast?.status === "forecast" ? condition(forecast.code) : undefined;

  return (
    <div className="mt-4 rounded-xl border border-blue-100 px-3 py-2.5 text-sm text-slate-700">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold text-slate-900">
        <CloudSun size={17} className="shrink-0 text-primary" aria-hidden="true" />
        <span>{labels.weatherTitle}</span>
        {report.location && <span className="min-w-0 break-words font-normal">· {report.location}</span>}
      </p>
      {forecast?.status === "forecast" ? (
        <>
          <ul className="mt-1 flex list-none flex-wrap gap-x-4 gap-y-1">
            {conditionKey && <li>{labels[conditionKey]}</li>}
            {forecast.low_c !== null && <li>{labels.weatherMin} {number.format(forecast.low_c)}°C</li>}
            {forecast.high_c !== null && <li>{labels.weatherMax} {number.format(forecast.high_c)}°C</li>}
            {forecast.rain_max !== null && <li>{labels.weatherRain}: {number.format(forecast.rain_max)}%</li>}
            {!conditionKey && forecast.low_c === null && forecast.high_c === null && forecast.rain_max === null && <li>{labels.weatherUnknown}</li>}
          </ul>
          <p className="mt-1 text-xs">
            {labels.weatherAttribution}: <a className="underline underline-offset-2" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a>
            {" · "}<a className="underline underline-offset-2" href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a>
            {" · "}<a className="underline underline-offset-2" href="https://www.geonames.org/" target="_blank" rel="noreferrer">GeoNames</a>
            {" · "}{labels.weatherAdapted}
          </p>
        </>
      ) : (
        <p className="mt-1">{fallback}</p>
      )}
    </div>
  );
}
