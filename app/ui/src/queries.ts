// What is read from the machine. The pages share it, and it's read again when they are shown

import { infiniteQueryOptions, QueryClient, queryOptions } from '@tanstack/react-query'

import { client, type ServiceName } from './client'

export const queryClient = new QueryClient({
  defaultOptions: {
    // The Wi-Fi of the machine has no access to the Internet, so the browser can believe that it's offline
    queries: { networkMode: 'always', retry: 1 },
    mutations: { networkMode: 'always' },
  },
})

export const statusQuery = queryOptions({
  queryKey: ['status'],
  queryFn: client.getStatus,
  refetchInterval: 30_000,
})
export const cameraStatusQuery = queryOptions({
  queryKey: ['camera'],
  queryFn: client.getCameraStatus,
  refetchInterval: 1_000,
})
export const picturesQuery = queryOptions({ queryKey: ['pictures'], queryFn: client.listPictures })
export const wifiHotspotDevicesQuery = queryOptions({
  queryKey: ['wifi-hotspot', 'devices'],
  queryFn: client.listWifiHotspotDevices,
  refetchInterval: 5_000,
})

export const logsQuery = (service?: ServiceName) =>
  queryOptions({ queryKey: ['logs', service], queryFn: () => client.getLogs(service), refetchInterval: 5_000 })

export const pisugarFirmwareQuery = queryOptions({
  queryKey: ['pisugar-firmware'],
  queryFn: client.getPisugarFirmware,
  // Another device can also start an update
  refetchInterval: ({ state }) => (state.data?.isUpdating ? 1_000 : 10_000),
})

// The same as in website/api.py
const EVENTS_PER_PAGE = 200

export const eventsQuery = infiniteQueryOptions({
  queryKey: ['events'],
  queryFn: ({ pageParam }) => client.listEvents(pageParam),
  initialPageParam: undefined as number | undefined,
  getNextPageParam: (lastEvents) => (lastEvents.length < EVENTS_PER_PAGE ? undefined : lastEvents.at(-1)?.id),
  refetchInterval: 30_000,
})

// The forms start with these values, so they must never be old ones: nothing is kept once the page is closed
export const timeLapseQuery = queryOptions({ queryKey: ['time-lapse'], queryFn: client.getTimeLapse, gcTime: 0 })
export const wifiHotspotQuery = queryOptions({ queryKey: ['wifi-hotspot'], queryFn: client.getWifiHotspot, gcTime: 0 })
export const wifiClientQuery = queryOptions({ queryKey: ['wifi-client'], queryFn: client.getWifiClient, gcTime: 0 })
