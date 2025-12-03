console.log("Volunteer.js Loaded");

// ------------------- FETCH LIVE DONATIONS -------------------
function fetchDonations() {
    $.getJSON("/api/new_donations", function(data) {
        let list = $("#donations-list");
        list.empty();

        data.foods.forEach(d => {
            list.append(`
                <div class="card">
                    <p>🍛 ${d.food_type} • ${d.quantity}</p>
                    <p>📍 ${d.location}</p>
                    <p>⏱ Pickup: ${d.pickup_time}</p>
                    <p>Donor: ${d.donor_contact}</p>

                    <form method="POST">
                        <input type="hidden" name="food_id" value="${d.id}">
                        <button type="submit">Accept Pickup</button>
                    </form>
                </div>
            `);
        });

        if(data.foods.length > 0) {
            document.getElementById("alertSound").play();
            if(Notification.permission === "granted") {
                new Notification("FoodConnect Alert", { body: "New donation available!" });
            }
        }
    });
}
if(Notification.permission !== "granted") Notification.requestPermission();

setInterval(fetchDonations, 5000);
fetchDonations();

// ------------------- LIVE LOCATION MAP -------------------
let map = L.map('map').setView([12.9716, 77.5946], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
}).addTo(map);

let volunteerMarker = L.marker([12.9716, 77.5946]).addTo(map).bindPopup("🗺️ My Live Location");

let directionsLayer = null; // To store route polyline

function updateLocation() {
    if(!navigator.geolocation) return;

    navigator.geolocation.getCurrentPosition(pos => {
        let lat = pos.coords.latitude;
        let lon = pos.coords.longitude;

        volunteerMarker.setLatLng([lat, lon]);
        map.setView([lat, lon], 13);

        $.post("/update_gps", JSON.stringify({ latitude: lat, longitude: lon }), 
            resp => console.log(resp),
        "json");

        // Draw route to first available donor
        $.getJSON("/api/new_donations", function(data) {
            if(data.foods.length === 0) return;

            let firstDonor = data.foods[0];
            if(!firstDonor.donor_lat || !firstDonor.donor_lng) return;

            let donorLatLng = [firstDonor.donor_lat, firstDonor.donor_lng];

            // Remove old route
            if(directionsLayer) {
                map.removeLayer(directionsLayer);
            }

            // Draw new route
            directionsLayer = L.Routing.control({
                waypoints: [
                    L.latLng(lat, lon),
                    L.latLng(donorLatLng[0], donorLatLng[1])
                ],
                lineOptions: { styles: [{ color: 'blue', opacity: 0.6, weight: 4 }] },
                addWaypoints: false,
                draggableWaypoints: false,
                fitSelectedRoutes: true,
                createMarker: () => null
            }).addTo(map);
        });
    });
}
setInterval(updateLocation, 5000);
updateLocation();

// ------------------- POVERTY HEATMAP -------------------
let povertyMap = L.map('poverty-map').setView([12.9716, 77.5946], 6);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
}).addTo(povertyMap);

// Normalize poverty score to 0-1
function normalizeScore(score, min=0, max=1){
    return (score - min) / (max - min);
}

$.getJSON("/static/poverty_data.json", function(data){
    let heatPoints = [];

    data.forEach(district => {
        district.areas.forEach(area => {
            // Add circle marker for each area
            L.circleMarker([area.lat, area.lng], {
                radius: 6,
                color: area.poverty_score > 0.7 ? 'red' : area.poverty_score > 0.4 ? 'orange' : 'green',
                fillOpacity: 0.8
            }).bindPopup(`<strong>${district.district} - ${area.area}</strong><br>Poverty Score: ${area.poverty_score}`)
            .addTo(povertyMap);

            // Add normalized heat point
            heatPoints.push([area.lat, area.lng, normalizeScore(area.poverty_score)]);
        });
    });

    // Auto-center map to fit all points
    if(heatPoints.length > 0){
        let latlngs = heatPoints.map(p => [p[0], p[1]]);
        let bounds = L.latLngBounds(latlngs);
        povertyMap.fitBounds(bounds);
    }

    // Add heatmap layer with better gradient
    L.heatLayer(heatPoints, {
        radius: 40,
        blur: 20,
        maxZoom: 16,
        gradient: {
            0.0: "green",
            0.4: "yellow",
            0.7: "orange",
            1.0: "red"
        }
    }).addTo(povertyMap);
});

// ------------------- HEATMAP LEGEND -------------------
let legend = L.control({position: "bottomleft"});
legend.onAdd = function() {
    let div = L.DomUtil.create("div", "heatmap-legend");
    div.innerHTML = `
        <strong>Poverty Level</strong>
        <p><span class="heat-red"></span> High (0.70 - 1.00)</p>
        <p><span class="heat-yellow"></span> Medium (0.40 - 0.69)</p>
        <p><span class="heat-green"></span> Low (0.00 - 0.39)</p>
    `;
    return div;
};
legend.addTo(povertyMap);
