/** A file in public/, wherever the page is hosted. */
export const asset = (path: string) => import.meta.env.BASE_URL + path
