document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('doctor-search');
    const searchButton = document.getElementById('search-button');
    const searchResults = document.getElementById('search-results');

    // Function to perform search
    function performSearch() {
        const query = searchInput.value.trim();
        
        if (query.length === 0) {
            searchResults.style.display = 'none';
            return;
        }

        // Make AJAX request to search endpoint
        fetch(`/search?query=${encodeURIComponent(query)}`)
            .then(response => response.json())
            .then(data => {
                // Clear previous results
                searchResults.innerHTML = '';
                
                if (data.length === 0) {
                    searchResults.innerHTML = '<div class="no-results">No doctors found matching your search.</div>';
                } else {
                    // Create HTML for each doctor
                    data.forEach(doctor => {
                        const doctorElement = document.createElement('div');
                        doctorElement.className = 'doctor-item';
                        doctorElement.innerHTML = `
                            <div class="doctor-info">
                                <h3>${doctor.name}</h3>
                                <p>${doctor.specialty}</p>
                            </div>
                            <div class="doctor-rating">
                                ${doctor.rating} ★
                            </div>
                        `;
                        searchResults.appendChild(doctorElement);
                    });
                }
                
                // Show results
                searchResults.style.display = 'block';
            })
            .catch(error => {
                console.error('Error searching for doctors:', error);
                searchResults.innerHTML = '<div class="no-results">An error occurred while searching. Please try again.</div>';
                searchResults.style.display = 'block';
            });
    }

    // Event listeners
    searchButton.addEventListener('click', performSearch);
    
    searchInput.addEventListener('keypress', function(event) {
        if (event.key === 'Enter') {
            performSearch();
        }
    });

    // Close results when clicking outside
    document.addEventListener('click', function(event) {
        if (!searchInput.contains(event.target) && 
            !searchButton.contains(event.target) && 
            !searchResults.contains(event.target)) {
            searchResults.style.display = 'none';
        }
    });
});