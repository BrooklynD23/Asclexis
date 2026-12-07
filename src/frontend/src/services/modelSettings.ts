/**
 * Model Settings API Service
 *
 * React Query hooks for model configuration:
 * - Hardware detection
 * - Tier selection and download
 * - External API configuration
 *
 * Phase 4B: Settings page integration.
 */

import { useRef } from 'react';
import { useQuery, useMutation, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { apiGet, apiPost, apiPut, apiPatch } from './api';

// Types

export interface HardwareInfo {
  ram_total_gb: number;
  ram_available_gb: number;
  cpu_cores: number;
  cpu_name: string | null;
  disk_free_gb: number;
  gpu_available: boolean;
  gpu_vram_gb: number | null;
  gpu_name: string | null;
  recommended_tier: string;
  max_supported_tier: string;
  detection_timestamp: string;
}

export interface TierCapabilityFlags {
  context_size: number;
  multimodal: boolean;
  function_calling: boolean;
  /** Derived from function_calling — a tier that cannot call tools cannot
   *  drive the assistant's plan/act/reflect loop. Disclosure only. */
  agentic_capable: boolean;
}

export interface TierStatus {
  tier: string;
  name: string;
  model: string | null;
  description: string;
  available: boolean;
  downloaded: boolean;
  requirements: Record<string, unknown>;
  can_run: boolean;
  /** Optional: older backends omit it. */
  capabilities?: TierCapabilityFlags;
}

export interface ModelSettings {
  current_tier: string;
  preferred_tier: string | null;
  recommended_tier: string;
  auto_detect_enabled: boolean;
  hardware_info: HardwareInfo;
  tier_availability: Record<string, TierStatus>;
  ocr_preference_enabled: boolean;
  ocr_effective: boolean;
  ocr_blockers: string[];
  agent_enabled: boolean;
}

export interface OcrSettingsResponse {
  ocr_preference_enabled: boolean;
  ocr_effective: boolean;
  ocr_blockers: string[];
}

export interface DiagnosticFixAction {
  type: string;
  label: string;
  command?: string | null;
  url?: string | null;
}

export interface DiagnosticComponent {
  id: string;
  label: string;
  status: 'ok' | 'warn' | 'error';
  detail: string;
  fix_actions: DiagnosticFixAction[];
}

export interface DiagnosticsListResponse {
  components: DiagnosticComponent[];
  checked_at: string;
}

export interface DownloadProgress {
  tier: string;
  status: 'pending' | 'downloading' | 'completed' | 'failed';
  progress: number;
  downloaded_bytes: number;
  total_bytes: number;
  path: string | null;
  error: string | null;
}

export interface TiersListResponse {
  tiers: TierStatus[];
  recommended_tier: string;
}

const QUERY_KEY = 'model-settings';

// API functions

async function getModelSettings(): Promise<ModelSettings> {
  return apiGet<ModelSettings>('/settings/model');
}

async function detectHardware(): Promise<HardwareInfo> {
  return apiPost<HardwareInfo>('/settings/model/detect');
}

async function setTier(tier: string): Promise<ModelSettings> {
  return apiPost<ModelSettings, { tier: string }>('/settings/model/tier', { tier });
}

async function getTiers(): Promise<TiersListResponse> {
  return apiGet<TiersListResponse>('/settings/model/tiers');
}

async function getDownloadProgress(): Promise<Record<string, DownloadProgress>> {
  return apiGet<Record<string, DownloadProgress>>('/settings/model/download-progress');
}

async function startDownload(tier: string): Promise<DownloadProgress> {
  return apiPost<DownloadProgress, { tier: string }>('/settings/model/download', { tier });
}

// React Query hooks

/**
 * Query hook for fetching current model settings.
 */
export function useModelSettings() {
  return useQuery({
    queryKey: [QUERY_KEY],
    queryFn: getModelSettings,
    staleTime: 30_000,
  });
}

/**
 * Mutation hook for running hardware detection.
 */
export function useDetectHardware() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: detectHardware,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY] });
    },
  });
}

/**
 * Mutation hook for setting model tier.
 */
export function useSetTier() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (tier: string) => setTier(tier),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY] });
    },
  });
}

/**
 * Query hook for listing all tiers.
 */
export function useTiers() {
  return useQuery({
    queryKey: [QUERY_KEY, 'tiers'],
    queryFn: getTiers,
    staleTime: 60_000,
  });
}

function hasActiveDownload(progress: Record<string, DownloadProgress> | undefined): boolean {
  return Object.values(progress ?? {}).some((p) => p.status === 'pending' || p.status === 'downloading');
}

// A tier the server reports as `failed` right after it was downloading may still complete: a second task can share its key
// (a second window's POST), and the server answers failed, then completed (HC-UISET-019). The poll goes on this long after
// the last active answer when the newest answer holds a failed tier, so the page still sees the completion.
const FAILED_GRACE_MS = 10_000;

// After a Download press the poll goes on for this long even if no answer shows the download yet: the one read after the POST
// can fail (a 429), and an idle answer must not end the poll of a download the server has started. Per client, like the cache.
const PRESS_POLL_MS = 30_000;
const pressedAt = new WeakMap<QueryClient, number>();

/**
 * Query hook for download progress. It polls every 2 s only while an answer says a download is pending or downloading (and
 * for FAILED_GRACE_MS after one, if a tier is reported failed, and for PRESS_POLL_MS after a Download press), and stops when
 * none is: polling forever was about 30
 * requests a minute from one address against the per-IP limit. A download that starts while nobody is polling is picked up
 * by a read on every mount (the app keeps answers fresh for 5 minutes, which would otherwise keep an idle one) and by the
 * read useStartDownload asks for after its POST.
 */
export function useDownloadProgress(enabled: boolean = false) {
  const queryClient = useQueryClient();
  const lastActiveAt = useRef(Number.NEGATIVE_INFINITY);
  return useQuery({
    queryKey: [QUERY_KEY, 'download-progress'],
    queryFn: getDownloadProgress,
    enabled,
    refetchOnMount: 'always',
    // A download started in another tab shows when the user comes back to this one (answers stay fresh for 5 minutes).
    refetchOnWindowFocus: 'always',
    refetchInterval: (query) => {
      const data = query.state.data;
      if (hasActiveDownload(data)) {
        lastActiveAt.current = Date.now();
        return 2000;
      }
      if (Date.now() - (pressedAt.get(queryClient) ?? Number.NEGATIVE_INFINITY) < PRESS_POLL_MS) return 2000;
      const failed = Object.values(data ?? {}).some((p) => p.status === 'failed');
      return failed && Date.now() - lastActiveAt.current < FAILED_GRACE_MS ? 2000 : false;
    },
  });
}

/**
 * Mutation hook for starting model download.
 */
export function useStartDownload() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (tier: string) => startDownload(tier),
    onSuccess: (response, tier) => {
      pressedAt.set(queryClient, Date.now());
      // The POST answer ({success, tier, message, status}) is not a progress entry: it carries no progress or byte counts. Its
      // status seeds the tier's first entry, with zeros for the rest, so the block shows the placeholder bar. Kept in the cache,
      // it holds every Download disabled and the poll on if the read that follows fails (a 429) and would otherwise leave an
      // idle answer, and a second press.
      if (response?.status) {
        const seed: DownloadProgress = { tier, status: response.status, progress: 0, downloaded_bytes: 0, total_bytes: 0, path: null, error: null };
        queryClient.setQueryData<Record<string, DownloadProgress>>([QUERY_KEY, 'download-progress'], (old) => ({ ...old, [tier]: seed }));
      }
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY, 'download-progress'] });
    },
  });
}

// External API settings

export interface ExternalApiSettings {
  use_external_api: boolean;
  provider: string;
  model: string;
  api_key_configured: boolean;
  /** D12: true while break-glass is weakening redaction. Absent on older backends. */
  redaction_break_glass?: boolean;
}

export interface ExternalApiSettingsSave {
  use_external_api: boolean;
  provider: string;
  api_key: string;
  model?: string;
  consent_acknowledged: boolean;
}

async function getExternalApiSettings(): Promise<ExternalApiSettings> {
  return apiGet<ExternalApiSettings>('/settings/model/external-api');
}

async function saveExternalApiSettings(data: ExternalApiSettingsSave): Promise<ExternalApiSettings> {
  return apiPut<ExternalApiSettings, ExternalApiSettingsSave>('/settings/model/external-api', data);
}

/**
 * Query hook for external API settings.
 */
export function useExternalApiSettings() {
  return useQuery({
    queryKey: [QUERY_KEY, 'external-api'],
    queryFn: getExternalApiSettings,
    staleTime: 30_000,
  });
}

/**
 * Mutation hook for saving external API settings.
 */
export function useSaveExternalApiSettings() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: ExternalApiSettingsSave) => saveExternalApiSettings(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY, 'external-api'] });
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY] });
    },
  });
}

// Active LLM provider (display only)

/** Mirrors the backend `ProviderInfoResponse` (api/model_settings.py). */
export interface ProviderInfo {
  llm_provider: string;
  llm_model: string;
  ollama_base_url: string;
  /** null when requested with probe=false. */
  available: boolean | null;
  /** As built by `get_llm_provider`: the provider that actually answers. */
  capabilities: ProviderCapabilities;
}

export interface ProviderCapabilities {
  context_len: number;
  multimodal: boolean;
  function_calling: boolean;
  streaming: boolean;
  provider_name: string;
  model_name: string;
}

async function getProviderInfo(): Promise<ProviderInfo> {
  // probe=false: names only; the server skips the availability probe (a model load on llama_cpp).
  return apiGet<ProviderInfo>('/settings/model/provider', { probe: 'false' });
}

/**
 * Query hook for the configured LLM provider and model.
 */
export function useProviderInfo() {
  return useQuery({
    queryKey: [QUERY_KEY, 'provider'],
    queryFn: getProviderInfo,
    staleTime: 30_000,
  });
}

// Timezone settings

async function fetchTimezone(): Promise<{ timezone: string }> {
  return apiGet<{ timezone: string }>('/settings/model/timezone');
}

async function saveTimezone(timezone: string): Promise<{ timezone: string }> {
  return apiPut<{ timezone: string }, { timezone: string }>(
    '/settings/model/timezone',
    { timezone }
  );
}

export function useTimezone() {
  return useQuery({
    queryKey: ['settings', 'timezone'],
    queryFn: fetchTimezone,
  });
}

export function useSaveTimezone() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (timezone: string) => saveTimezone(timezone),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings', 'timezone'] });
      // Streak days are bucketed in the profile time zone.
      queryClient.invalidateQueries({ queryKey: ['gamification', 'streaks'] });
    },
  });
}

// Voice settings

async function fetchVoiceSettings(): Promise<{ voice_logging_enabled: boolean; voice_modal_seen: boolean }> {
  return apiGet('/settings/model/voice');
}

async function saveVoiceSettings(data: { voice_logging_enabled?: boolean; voice_modal_seen?: boolean }) {
  return apiPatch('/settings/model/voice', data);
}

export function useVoiceSettings() {
  return useQuery({
    queryKey: ['settings', 'voice'],
    queryFn: fetchVoiceSettings,
  });
}

export function useSaveVoiceSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveVoiceSettings,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings', 'voice'] });
    },
  });
}

// Gamification display settings (C-GAM2B)

export interface GamificationSettings {
  streaks_hidden: boolean;
}

async function fetchGamificationSettings(): Promise<GamificationSettings> {
  return apiGet('/settings/model/gamification');
}

async function saveGamificationSettings(data: { streaks_hidden?: boolean }): Promise<GamificationSettings> {
  return apiPatch('/settings/model/gamification', data);
}

export function useGamificationSettings() {
  return useQuery({
    queryKey: ['settings', 'gamification'],
    queryFn: fetchGamificationSettings,
  });
}

export function useSaveGamificationSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveGamificationSettings,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings', 'gamification'] });
    },
  });
}

// Agent toggle (AGENT-ENABLED-TOGGLE, RRSI-OQ-9)

async function saveAgentSettings(agent_enabled: boolean): Promise<{ agent_enabled: boolean }> {
  return apiPatch('/settings/model/agent', { agent_enabled });
}

export function useSaveAgentSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveAgentSettings,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY] });
    },
  });
}

// OCR preference & environment diagnostics

async function saveOcrPreference(ocr_preference_enabled: boolean): Promise<OcrSettingsResponse> {
  return apiPatch<OcrSettingsResponse, { ocr_preference_enabled: boolean }>(
    '/settings/model/ocr',
    { ocr_preference_enabled }
  );
}

async function fetchDiagnostics(): Promise<DiagnosticsListResponse> {
  return apiGet<DiagnosticsListResponse>('/settings/model/diagnostics');
}

async function recheckDiagnostics(): Promise<DiagnosticsListResponse> {
  return apiPost<DiagnosticsListResponse>('/settings/model/diagnostics/recheck');
}

export function useSaveOcrPreference() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveOcrPreference,
    onSuccess: (response) => {
      // The PATCH answer carries the three OCR fields, so they are written into the settings in the cache. Invalidating the
      // whole key asked for the settings, the tiers, the download progress, the external API and the diagnostics again, about
      // six reads per toggle from one address, and the per-IP limiter answered 429 after a few toggles. Only the diagnostics
      // list depends on the OCR state and is read again.
      queryClient.setQueryData<ModelSettings>([QUERY_KEY], (old) => (old ? { ...old, ...response } : old));
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY, 'diagnostics'] });
    },
  });
}

export function useEnvironmentDiagnostics() {
  return useQuery({
    queryKey: [QUERY_KEY, 'diagnostics'],
    queryFn: fetchDiagnostics,
    staleTime: 15_000,
  });
}

export function useRecheckDiagnostics() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: recheckDiagnostics,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY, 'diagnostics'] });
    },
  });
}
