/** The two options to start yt-dlp with, before your own. */
export const args: string[];
/** The folder for yt-dlp's --plugin-dirs. */
export const pluginDir: string;
/** youtube-dl-exec, or yt-dlp-exec, with the plugin in every call. Its functions and answers stay the same. */
export function withSuprsonic<T extends (...args: any[]) => any>(youtubedl: T, name?: string): T;
