"""Editorial content for the public About & Contact page.

Add approved media in app/static/images/client/editorial/ (or provide a
trusted HTTPS Cloudinary URL). Nothing here creates database records.
"""

# Official public contact details supplied by MINIART.
# Environment variables of the same name can override these defaults.
MINIART_WHATSAPP_NUMBER = "917798010393"
# MINIART_INSTAGRAM_URL = "https://www.instagram.com/_.miniart_03"
MINIART_CONTACT_EMAIL = "miniart.0623@gmail.com"

MAKER_MESSAGE = [
    # Add one string per paragraph of the maker's actual message.
    "Hello, As the owner and artist behind Miniart, my motto is to deliver the handmade creations at affordable, reasonable prices. Every piece I make is crafted with care, keeping your desired needs and emotions in mind.",
    
    "At Miniart, customers have the freedom to express their ideas, share their expectations, and watch their imaginations come to life. Whether it's a special occasion or a thoughtful gift, just tell me the event and the recipient’s interests and I’ll suggest the most fitting handmade gift ideas.",

    "This personalized approach inspires me to explore new forms of craft every day and that’s truly the most exciting part of Miniart!"
]

MILESTONES = [
    # {"title": "...", "description": "...", "image": "images/client/editorial/achievement.webp", "alt": "..."},
    {
        "title": "Young Entrepreneur 2026, Goa",
        "description": "MiniArt recently celebrated a significant milestone as its founder, Nelamy Savia Costa, was honoured with the Young Entrepreneur Award 2026, presented by the Directorate of Higher Education, Government of Goa.",
        "autoplay": True,
        "visible": 1,
        "images": [
            { "src": "images/client/editorial/achv_21.webp", "alt": "achv_21" },
            { "src": "images/client/editorial/achv_22.webp", "alt": "achv_22" }
        ]
    },
    
    {
        "title": "Logo design",
        "description": "A proud milestone for Miniart — designing the official logo for the School of Chemical Sciences, Goa University, Goa. An achievement that reflects our creativity and passion for design.",
        "image": "images/client/editorial/achv_1.webp",
        "alt": "achv_1"
    }
]

ACTIVITIES = [
    # Same structure as MILESTONES. Use a separate entry for each activity.
    {
            "title": "Impression Artwork at St. Xavier’s",
            "description": (
                "I am sincerely grateful to St. Xavier’s Higher Secondary School, Mapusa, for giving me the wonderful opportunity to serve as a resource person for the Std. XI Science students through my 30-hour course, Impression Artwork.\n\n"
                
                "The course introduced students to various creative techniques, including bottle painting, grid drawing, shadow art, pipe-cleaner crafts, sketching, and shading, while encouraging them to explore the entrepreneurial potential of their artistic skills.\n\n"
                
                "Seeing the students enjoy and actively participate made the experience truly fulfilling. It was indeed a rewarding experience!"
            ),
            "autoplay": True,
            "visible": 1,
            "images": [
                { "src": "images/client/editorial/activity_1/act_11.webp", "alt": "act_11" },
                { "src": "images/client/editorial/activity_1/act_12.webp", "alt": "act_12" },
                { "src": "images/client/editorial/activity_1/act_13.webp", "alt": "act_13" },
                { "src": "images/client/editorial/activity_1/act_14.webp", "alt": "act_14" },
                { "src": "images/client/editorial/activity_1/act_15.webp", "alt": "act_15" },
                { "src": "images/client/editorial/activity_1/act_16.webp", "alt": "act_16" },
                { "src": "images/client/editorial/activity_1/act_17.webp", "alt": "act_17" },
                { "src": "images/client/editorial/activity_1/act_18.webp", "alt": "act_18" },
                { "src": "images/client/editorial/activity_1/act_19.webp", "alt": "act_19" }
            ]
        }
]

GALLERY = [
    # Photo: {"image": "images/client/editorial/photo.webp", "alt": "...", "caption": "...", "source_url": "https://www.instagram.com/p/.../"},
    # Reel: {"image": "images/client/editorial/reel-cover.webp", "alt": "...", "caption": "...", "source_url": "https://www.instagram.com/reel/.../", "kind": "reel"},
    # Optional local/HTTPS video file: add "video": "images/client/editorial/making.mp4".
    # Use "wide": True for a larger mosaic tile.
]
