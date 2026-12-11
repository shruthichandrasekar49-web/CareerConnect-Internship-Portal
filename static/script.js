const heroButton = document.querySelector(".hero button");

if (heroButton) {
    heroButton.addEventListener("click", function() {
        alert("Welcome to CareerConnect! Explore your career opportunities.");
    });
}
console.log("JavaScript connected successfully!");
const searchInput = document.getElementById("searchInput");
const locationFilter = document.getElementById("locationFilter");

const internshipCards = document.querySelectorAll(".internship-card");

function filterInternships() {

    const searchValue = searchInput.value.toLowerCase();
    const selectedLocation = locationFilter.value.toLowerCase();

    internshipCards.forEach(function(card) {

        const cardText = card.innerText.toLowerCase();
        const cardLocation = card.dataset.location || "";

        const matchesSearch = cardText.includes(searchValue);

        const matchesLocation =
            selectedLocation === "" ||
            cardLocation.includes(selectedLocation);

        if (matchesSearch && matchesLocation) {
            card.style.display = "block";
        } else {
            card.style.display = "none";
        }

    });
}

searchInput.addEventListener("input", filterInternships);
locationFilter.addEventListener("change", filterInternships);