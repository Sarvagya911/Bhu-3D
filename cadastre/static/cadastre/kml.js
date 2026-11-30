'use strict';

function parseKmlFootprint(text) {
    const namespace = 'http://www.opengis.net/kml/2.2';
    const document = new DOMParser().parseFromString(text, 'application/xml');
    const root = document.documentElement;
    if (document.doctype || root.localName !== 'kml' || root.namespaceURI !== namespace ||
        document.querySelector('parsererror')) {
        throw new Error('Choose a valid KML 2.2 file without a document type.');
    }

    const children = (node, name) => Array.from(node.children).filter(
        child => child.namespaceURI === namespace && child.localName === name);
    const placemarks = Array.from(root.getElementsByTagNameNS(namespace, 'Placemark'));
    const parcels = placemarks.filter(mark => children(mark, 'ExtendedData').some(
        data => children(data, 'Data').some(entry => entry.getAttribute('name') === 'kind' &&
            children(entry, 'value')[0]?.textContent.trim() === 'parcel')));
    const candidates = parcels.length ? parcels : placemarks;
    if (candidates.length !== 1) {
        throw new Error('Import a KML file with one footprint placemark or one labelled parcel.');
    }

    function polygons(node) {
        return Array.from(node.children).flatMap(child => {
            if (child.namespaceURI !== namespace) return [];
            if (child.localName === 'Polygon') return [child];
            if (child.localName === 'MultiGeometry') return polygons(child);
            if (['Point', 'LineString', 'Model', 'Track', 'MultiTrack'].includes(child.localName)) {
                throw new Error('The selected KML placemark must contain only polygon geometry.');
            }
            return [];
        });
    }

    function ring(boundary) {
        const linearRings = children(boundary, 'LinearRing');
        const coordinateNodes = linearRings.length === 1 ? children(linearRings[0], 'coordinates') : [];
        const coordinates = coordinateNodes.length === 1 ? coordinateNodes[0] : null;
        const raw = coordinates?.textContent.trim();
        if (!raw) throw new Error('A KML boundary has no coordinates.');
        const points = raw.split(/\s+/).map(tuple => {
            const fields = tuple.split(',');
            if (fields.length < 2 || fields.length > 3 ||
                fields.some(field => !field || !Number.isFinite(Number(field)))) {
                throw new Error('A KML boundary contains invalid coordinates.');
            }
            return fields.slice(0, 2).map(Number);
        });
        if (points.length < 4 || points[0].some((value, index) => value !== points.at(-1)[index])) {
            throw new Error('KML boundary rings must be closed and have at least three vertices.');
        }
        return points;
    }

    const parts = polygons(candidates[0]).map(polygon => {
        const outer = children(polygon, 'outerBoundaryIs');
        if (outer.length !== 1) throw new Error('A KML polygon must have one exterior boundary.');
        return [ring(outer[0]), ...children(polygon, 'innerBoundaryIs').map(ring)];
    });
    if (!parts.length) throw new Error('The selected KML placemark contains no polygons.');
    return parts.length === 1
        ? {type: 'Polygon', coordinates: parts[0]}
        : {type: 'MultiPolygon', coordinates: parts};
}
