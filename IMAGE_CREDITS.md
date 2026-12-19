# Image credits

All photos are our own picks from Wikimedia Commons, and the app labels them "Illustrative photos".
Mock (fictional) restaurants and dishes use the hand-matched files below. `place:` photos show real
(unnamed) restaurant interiors and kitchens, used only to illustrate our fictional restaurants. Swiggy
restaurants and dishes (live / replay) get the photo of their FOOD TYPE from these same files (the
categories in `backend/app/data/categories.json`), never Swiggy's own images. Each file is public domain /
CC0 / CC BY / CC BY-SA; author and licence below.

Veg rule (19 Dec): `shows_meat` in `frontend/public/images/credits.json` says whether a photo shows meat,
fish or egg (checked by eye; unclear photos count as meat). Veg dishes and pure-veg / Jain-type
restaurants only ever get photos with `shows_meat: false`; if there is none for that food, the app shows
the restaurant's own place photo (one without meat in it), else a neutral veg meal (`m-gl-1.jpg`), and the
emoji only if a file fails to load. `backend/tests/test_photos.py` checks this.

| Used for | Author | Licence | Source |
|---|---|---|---|
| restaurant:r-tawa-tales | Nithyasrm | CC BY-SA 4.0 | [Triangle paratha (cropped).JPG](https://commons.wikimedia.org/wiki/File:Triangle_paratha_(cropped).JPG) |
| place:r-tawa-tales-1 | Barun | CC BY-SA 3.0 | [Indiandhaba-interior.jpg](https://commons.wikimedia.org/wiki/File:Indiandhaba-interior.jpg) |
| place:r-tawa-tales-2 | Charles Haynes | CC BY-SA 2.0 | [Mise en place for hot station.jpg](https://commons.wikimedia.org/wiki/File:Mise_en_place_for_hot_station.jpg) |
| restaurant:r-butter-and-bones | kspoddar | CC BY-SA 2.0 | [Chickentandoori.jpg](https://commons.wikimedia.org/wiki/File:Chickentandoori.jpg) |
| place:r-butter-and-bones-1 | artes1015 | CC BY-SA 4.0 | [बैंगलोर में रेस्तरां.jpg](https://commons.wikimedia.org/wiki/File:%E0%A4%AC%E0%A5%88%E0%A4%82%E0%A4%97%E0%A4%B2%E0%A5%8B%E0%A4%B0_%E0%A4%AE%E0%A5%87%E0%A4%82_%E0%A4%B0%E0%A5%87%E0%A4%B8%E0%A5%8D%E0%A4%A4%E0%A4%B0%E0%A4%BE%E0%A4%82.jpg) |
| place:r-butter-and-bones-2 | Raysonho @ Open Grid Scheduler / Grid Engine | CC0 | [RestaurantKitchen.jpg](https://commons.wikimedia.org/wiki/File:RestaurantKitchen.jpg) |
| restaurant:r-dosa-dynamics | Yakshitha | CC BY-SA 4.0 | [Masala Dosa 2023.jpg](https://commons.wikimedia.org/wiki/File:Masala_Dosa_2023.jpg) |
| place:r-dosa-dynamics-1 | Aleksandr Zykov from Russia | CC BY-SA 2.0 | [Chennai (8748083866).jpg](https://commons.wikimedia.org/wiki/File:Chennai_(8748083866).jpg) |
| place:r-dosa-dynamics-2 | Pohled 111 | CC BY-SA 4.0 | [Nářadí a nádobí pro velkokapacitní kuchyně.jpg](https://commons.wikimedia.org/wiki/File:N%C3%A1%C5%99ad%C3%AD_a_n%C3%A1dob%C3%AD_pro_velkokapacitn%C3%AD_kuchyn%C4%9B.jpg) |
| restaurant:r-momo-lab | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| place:r-momo-lab-1 | KQuhen | CC BY-SA 4.0 | [Khuushuur Ulaanbaatar restaurant.jpg](https://commons.wikimedia.org/wiki/File:Khuushuur_Ulaanbaatar_restaurant.jpg) |
| place:r-momo-lab-2 | 湖の国の王子 | CC BY-SA 3.0 | [Standard-Kitchen.jpg](https://commons.wikimedia.org/wiki/File:Standard-Kitchen.jpg) |
| place:r-midnight-maggi-1 | Anandha abirami Govindan | CC BY 3.0 | [Restaurant image.jpg](https://commons.wikimedia.org/wiki/File:Restaurant_image.jpg) |
| restaurant:r-crust-and-crumbs | Bex Walton from London, England | CC BY 2.0 | [Neapolitan pizza at Trappica (48701940197).jpg](https://commons.wikimedia.org/wiki/File:Neapolitan_pizza_at_Trappica_(48701940197).jpg) |
| place:r-crust-and-crumbs-1 | Vyacheslav Argenberg | CC BY 4.0 | [Pondicherry, Cafe, India.jpg](https://commons.wikimedia.org/wiki/File:Pondicherry,_Cafe,_India.jpg) |
| place:r-crust-and-crumbs-2 | OOO "ОЛИМП ГРУПП" | CC BY-SA 3.0 | [Kuchnia v restorane.jpg](https://commons.wikimedia.org/wiki/File:Kuchnia_v_restorane.jpg) |
| restaurant:r-biryani-bandits | Garrett Ziegler from New York, United States | CC BY 2.0 | [Hyderabadi Chicken Biryani.jpg](https://commons.wikimedia.org/wiki/File:Hyderabadi_Chicken_Biryani.jpg) |
| place:r-biryani-bandits-1 | Kaabo Hostel | CC BY-SA 4.0 | [Pictureofrestaurantandcommonarea.jpg](https://commons.wikimedia.org/wiki/File:Pictureofrestaurantandcommonarea.jpg) |
| restaurant:r-kathi-kahani | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| place:r-kathi-kahani-1 | Aleksandr Zykov from Russia | CC BY-SA 2.0 | [Varanasi (8748085876).jpg](https://commons.wikimedia.org/wiki/File:Varanasi_(8748085876).jpg) |
| restaurant:r-green-leaf-thali | GracinhaMarco Abundo | CC BY 2.0 | [Vegetarian Curry.jpeg](https://commons.wikimedia.org/wiki/File:Vegetarian_Curry.jpeg) |
| restaurant:r-thick-and-frosty | USDA photo by: Ken Hammond | Public domain | [StrawberrySundae.jpg](https://commons.wikimedia.org/wiki/File:StrawberrySundae.jpg) |
| restaurant:r-burger-bureau | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| restaurant:r-chaat-chowk | Rupamdas75 | CC BY-SA 4.0 | [Dahi puri, Doi phuchka.jpg](https://commons.wikimedia.org/wiki/File:Dahi_puri,_Doi_phuchka.jpg) |
| restaurant:r-coastal-curry | Ferdous | CC BY-SA 4.0 | [Ilish fish curry in Bangladesh .jpg](https://commons.wikimedia.org/wiki/File:Ilish_fish_curry_in_Bangladesh_.jpg) |
| restaurant:r-sweet-tooth | Sapra5379 | CC BY-SA 4.0 | [Gulab-jamun-wallpaper-1.jpg](https://commons.wikimedia.org/wiki/File:Gulab-jamun-wallpaper-1.jpg) |
| restaurant:r-early-bird | Dhaval Surana | CC BY-SA 4.0 | [Poha and Chai.jpg](https://commons.wikimedia.org/wiki/File:Poha_and_Chai.jpg) |
| dish:m-mm-4 | Dadhichbittu007 | CC BY-SA 4.0 | [Chai In Sakora.jpg](https://commons.wikimedia.org/wiki/File:Chai_In_Sakora.jpg) |
| dish:m-mm-5 | Peachyeung316 | CC BY-SA 4.0 | [Homemade Chow mein with shrimps and meat with a choy and Choung.jpg](https://commons.wikimedia.org/wiki/File:Homemade_Chow_mein_with_shrimps_and_meat_with_a_choy_and_Choung.jpg) |
| dish:m-mm-8 | FotoosVanRobin from Netherlands | CC BY-SA 2.0 | [Chocolate Fondant.jpg](https://commons.wikimedia.org/wiki/File:Chocolate_Fondant.jpg) |
| dish:m-bb-1 | Yuvraj Singh 97 | CC BY-SA 4.0 | [Butter Chicken & Butter Naan - Home - Chandigarh - India - 0006.jpg](https://commons.wikimedia.org/wiki/File:Butter_Chicken_%26_Butter_Naan_-_Home_-_Chandigarh_-_India_-_0006.jpg) |
| dish:m-bb-2 | Meghana Mohanty | CC BY-SA 4.0 | [Paneer tikka.jpg](https://commons.wikimedia.org/wiki/File:Paneer_tikka.jpg) |
| dish:m-bb-3 | Radhikamprabhu82 | CC BY-SA 4.0 | [Punjabi style Dal Makhani.jpg](https://commons.wikimedia.org/wiki/File:Punjabi_style_Dal_Makhani.jpg) |
| dish:m-bb-4 | Sapra5379 | CC BY-SA 4.0 | [Gulab-jamun-wallpaper-1.jpg](https://commons.wikimedia.org/wiki/File:Gulab-jamun-wallpaper-1.jpg) |
| dish:m-bb-5 | kspoddar | CC BY-SA 2.0 | [Tandoorimumbai.jpg](https://commons.wikimedia.org/wiki/File:Tandoorimumbai.jpg) |
| dish:m-bb-7 | snowpea&amp;bokchoi | CC BY 2.0 | [Annapurna Naan.jpg](https://commons.wikimedia.org/wiki/File:Annapurna_Naan.jpg) |
| dish:m-bb-8 | Raksanand | CC BY-SA 4.0 | [Salt lassi.jpg](https://commons.wikimedia.org/wiki/File:Salt_lassi.jpg) |
| dish:m-bb-9 | Mahi Tatavarty | CC BY-SA 4.0 | ["Hyderabadi Dum Biryani".jpg](https://commons.wikimedia.org/wiki/File:%22Hyderabadi_Dum_Biryani%22.jpg) |
| dish:m-dd-1 | Yakshitha | CC BY-SA 4.0 | [Masala Dosa 2023.jpg](https://commons.wikimedia.org/wiki/File:Masala_Dosa_2023.jpg) |
| dish:m-dd-2 | Soumya dey at English Wikipedia | CC BY-SA 3.0 | [Idli Sambar.JPG](https://commons.wikimedia.org/wiki/File:Idli_Sambar.JPG) |
| dish:m-dd-3 | Lubnakarim06 | CC BY-SA 4.0 | [Medu Vada.JPG](https://commons.wikimedia.org/wiki/File:Medu_Vada.JPG) |
| dish:m-dd-4 | Vee Satayamas from Bangkok, Thailand | CC BY 2.0 | [Dosa at Sri Ganesha Restauran, Bangkok (44570742744).jpg](https://commons.wikimedia.org/wiki/File:Dosa_at_Sri_Ganesha_Restauran,_Bangkok_(44570742744).jpg) |
| dish:m-dd-7 | Vallari.a | CC BY-SA 4.0 | [Filter kaapi.JPG](https://commons.wikimedia.org/wiki/File:Filter_kaapi.JPG) |
| dish:m-dd-8 | Xamtra | CC BY-SA 4.0 | [KEsari baat.jpg](https://commons.wikimedia.org/wiki/File:KEsari_baat.jpg) |
| dish:m-tt-1 | Nithyasrm | CC BY-SA 4.0 | [Triangle paratha (cropped).JPG](https://commons.wikimedia.org/wiki/File:Triangle_paratha_(cropped).JPG) |
| dish:m-tt-2 | Nithyasrm | CC BY-SA 4.0 | [Triangle paratha (cropped).JPG](https://commons.wikimedia.org/wiki/File:Triangle_paratha_(cropped).JPG) |
| dish:m-tt-3 | Nithyasrm | CC BY-SA 4.0 | [Triangle paratha (cropped).JPG](https://commons.wikimedia.org/wiki/File:Triangle_paratha_(cropped).JPG) |
| dish:m-tt-5 | GracinhaMarco Abundo | CC BY 2.0 | [Vegetarian Curry.jpeg](https://commons.wikimedia.org/wiki/File:Vegetarian_Curry.jpeg) |
| dish:m-tt-6 | Nitin | CC BY-SA 2.0 | [Mint lassi.jpg](https://commons.wikimedia.org/wiki/File:Mint_lassi.jpg) |
| dish:m-tt-7 | stu spivack | CC BY-SA 2.0 | [Kheer.jpg](https://commons.wikimedia.org/wiki/File:Kheer.jpg) |
| dish:m-ml-1 | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| dish:m-ml-2 | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| dish:m-ml-3 | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| dish:m-ml-4 | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| dish:m-ml-6 | m-louis from Osaka | CC BY-SA 2.0 | [Thukpa, Tibetan noodle in Osaka, Japan.jpg](https://commons.wikimedia.org/wiki/File:Thukpa,_Tibetan_noodle_in_Osaka,_Japan.jpg) |
| dish:m-ml-7 | Vyacheslav Argenberg | CC BY 4.0 | [Koh Mak, Thailand, Fried rice with seafood, Thai fried rice.jpg](https://commons.wikimedia.org/wiki/File:Koh_Mak,_Thailand,_Fried_rice_with_seafood,_Thai_fried_rice.jpg) |
| dish:m-ml-8 | Kushal Goyal | CC BY-SA 3.0 | [Momo nepal.jpg](https://commons.wikimedia.org/wiki/File:Momo_nepal.jpg) |
| dish:m-ml-9 | Melissa Doroquez | CC BY-SA 2.0 | [Iced Tea from flickr.jpg](https://commons.wikimedia.org/wiki/File:Iced_Tea_from_flickr.jpg) |
| dish:m-cc-1 | Bex Walton from London, England | CC BY 2.0 | [Neapolitan pizza at Trappica (48701940197).jpg](https://commons.wikimedia.org/wiki/File:Neapolitan_pizza_at_Trappica_(48701940197).jpg) |
| dish:m-cc-2 | igorovsyannykov | CC0 | [Pizza-3007395.jpg](https://commons.wikimedia.org/wiki/File:Pizza-3007395.jpg) |
| dish:m-cc-3 | igorovsyannykov | CC0 | [Pizza-3007395.jpg](https://commons.wikimedia.org/wiki/File:Pizza-3007395.jpg) |
| dish:m-cc-4 | igorovsyannykov | CC0 | [Pizza-3007395.jpg](https://commons.wikimedia.org/wiki/File:Pizza-3007395.jpg) |
| dish:m-cc-5 | Popo le Chien | CC BY-SA 3.0 | [Garlicbread.jpg](https://commons.wikimedia.org/wiki/File:Garlicbread.jpg) |
| dish:m-cc-6 | StockSnap | CC0 | [French Fries.JPG](https://commons.wikimedia.org/wiki/File:French_Fries.JPG) |
| dish:m-cc-7 | igorovsyannykov | CC0 | [Pizza-3007395.jpg](https://commons.wikimedia.org/wiki/File:Pizza-3007395.jpg) |
| dish:m-cc-8 | Ɱ | CC BY-SA 3.0 | [Chocolatebrownie.JPG](https://commons.wikimedia.org/wiki/File:Chocolatebrownie.JPG) |
| dish:m-cc-9 | Simon Cousins from High Wycombe, England | CC BY 2.0 | [Tumbler of cola with ice.jpg](https://commons.wikimedia.org/wiki/File:Tumbler_of_cola_with_ice.jpg) |
| dish:m-bz-1 | Mahi Tatavarty | CC BY-SA 4.0 | ["Hyderabadi Dum Biryani".jpg](https://commons.wikimedia.org/wiki/File:%22Hyderabadi_Dum_Biryani%22.jpg) |
| dish:m-bz-2 | Garrett Ziegler from New York, United States | CC BY 2.0 | [Hyderabadi Chicken Biryani.jpg](https://commons.wikimedia.org/wiki/File:Hyderabadi_Chicken_Biryani.jpg) |
| dish:m-bz-3 | Phadke09 | CC BY-SA 4.0 | [Vegetable Biryani IMG 001.jpg](https://commons.wikimedia.org/wiki/File:Vegetable_Biryani_IMG_001.jpg) |
| dish:m-bz-5 | Charles Haynes | CC BY-SA 2.0 | [Chicken 65.jpg](https://commons.wikimedia.org/wiki/File:Chicken_65.jpg) |
| dish:m-bz-6 | Mahi Tatavarty | CC BY-SA 4.0 | ["Hyderabadi Dum Biryani".jpg](https://commons.wikimedia.org/wiki/File:%22Hyderabadi_Dum_Biryani%22.jpg) |
| dish:m-bz-7 | Muzammil | CC BY-SA 4.0 | [Double ka meetha with a big spoon.jpg](https://commons.wikimedia.org/wiki/File:Double_ka_meetha_with_a_big_spoon.jpg) |
| dish:m-bz-8 | Swathi sri srinivasa raghavan | CC0 | [Masala soda.jpg](https://commons.wikimedia.org/wiki/File:Masala_soda.jpg) |
| dish:m-gl-1 | GracinhaMarco Abundo | CC BY 2.0 | [Vegetarian Curry.jpeg](https://commons.wikimedia.org/wiki/File:Vegetarian_Curry.jpeg) |
| dish:m-gl-2 | GracinhaMarco Abundo | CC BY 2.0 | [Vegetarian Curry.jpeg](https://commons.wikimedia.org/wiki/File:Vegetarian_Curry.jpeg) |
| dish:m-gl-3 | GracinhaMarco Abundo | CC BY 2.0 | [Vegetarian Curry.jpeg](https://commons.wikimedia.org/wiki/File:Vegetarian_Curry.jpeg) |
| dish:m-gl-9 | Nitin | CC BY-SA 2.0 | [Mint lassi.jpg](https://commons.wikimedia.org/wiki/File:Mint_lassi.jpg) |
| dish:m-tf-1 | Renee Comet (Photographer) | Public domain | [Strawberry milk shake (cropped).jpg](https://commons.wikimedia.org/wiki/File:Strawberry_milk_shake_(cropped).jpg) |
| dish:m-tf-2 | Richard Huber | CC BY-SA 3.0 | [Affogato al Caffe.jpg](https://commons.wikimedia.org/wiki/File:Affogato_al_Caffe.jpg) |
| dish:m-tf-4 | Renee Comet (Photographer) | Public domain | [Strawberry milk shake (cropped).jpg](https://commons.wikimedia.org/wiki/File:Strawberry_milk_shake_(cropped).jpg) |
| dish:m-tf-5 | Ɱ | CC BY-SA 3.0 | [Chocolatebrownie.JPG](https://commons.wikimedia.org/wiki/File:Chocolatebrownie.JPG) |
| dish:m-tf-6 | Parkerman &amp; Christie from San Diego, USA | CC BY 2.0 | [Waffles with Strawberries.jpg](https://commons.wikimedia.org/wiki/File:Waffles_with_Strawberries.jpg) |
| dish:m-tf-8 | Popo le Chien | CC BY-SA 3.0 | [Garlicbread.jpg](https://commons.wikimedia.org/wiki/File:Garlicbread.jpg) |
| dish:m-kk-1 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-2 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-3 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-4 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-5 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-7 | Satyajit Dhawale (Satyajit888) | CC BY-SA 4.0 | [Kolkata Rolls.jpg](https://commons.wikimedia.org/wiki/File:Kolkata_Rolls.jpg) |
| dish:m-kk-8 | Kanikatwl | CC BY-SA 4.0 | [Shikanji- served with pomegranate,grated apple and mint.jpg](https://commons.wikimedia.org/wiki/File:Shikanji-_served_with_pomegranate,grated_apple_and_mint.jpg) |
| dish:m-bu-1 | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| dish:m-bu-2 | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| dish:m-bu-3 | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| dish:m-bu-4 | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| dish:m-bu-5 | StockSnap | CC0 | [French Fries.JPG](https://commons.wikimedia.org/wiki/File:French_Fries.JPG) |
| dish:m-bu-6 | James Palinsad | CC BY-SA 2.0 | [Chicken Nuggets.jpg](https://commons.wikimedia.org/wiki/File:Chicken_Nuggets.jpg) |
| dish:m-bu-7 | Roee Shpernik | CC BY-SA 4.0 | [המבורגר טבעוני.jpg](https://commons.wikimedia.org/wiki/File:%D7%94%D7%9E%D7%91%D7%95%D7%A8%D7%92%D7%A8_%D7%98%D7%91%D7%A2%D7%95%D7%A0%D7%99.jpg) |
| dish:m-bu-8 | Acidburn24m at English Wikipedia | Public domain | [Soft Ice cream.jpg](https://commons.wikimedia.org/wiki/File:Soft_Ice_cream.jpg) |
| dish:m-bu-9 | Melissa Doroquez | CC BY-SA 2.0 | [Iced Tea from flickr.jpg](https://commons.wikimedia.org/wiki/File:Iced_Tea_from_flickr.jpg) |
| dish:m-cx-1 | Rupamdas75 | CC BY-SA 4.0 | [Dahi puri, Doi phuchka.jpg](https://commons.wikimedia.org/wiki/File:Dahi_puri,_Doi_phuchka.jpg) |
| dish:m-cx-2 | Rupamdas75 | CC BY-SA 4.0 | [Dahi puri, Doi phuchka.jpg](https://commons.wikimedia.org/wiki/File:Dahi_puri,_Doi_phuchka.jpg) |
| dish:m-cy-1 | Ferdous | CC BY-SA 4.0 | [Ilish fish curry in Bangladesh .jpg](https://commons.wikimedia.org/wiki/File:Ilish_fish_curry_in_Bangladesh_.jpg) |
| dish:m-cy-2 | Vis M | CC BY-SA 4.0 | [Prawns roast from Kerala.jpg](https://commons.wikimedia.org/wiki/File:Prawns_roast_from_Kerala.jpg) |
| dish:m-cy-3 | VinPrasad | CC BY-SA 4.0 | [Appam - அப்பம்.jpg](https://commons.wikimedia.org/wiki/File:Appam_-_%E0%AE%85%E0%AE%AA%E0%AF%8D%E0%AE%AA%E0%AE%AE%E0%AF%8D.jpg) |
| dish:m-cy-7 | Ferdous | CC BY-SA 4.0 | [Ilish fish curry in Bangladesh .jpg](https://commons.wikimedia.org/wiki/File:Ilish_fish_curry_in_Bangladesh_.jpg) |
| dish:m-cy-8 | stu spivack | CC BY-SA 2.0 | [Kheer.jpg](https://commons.wikimedia.org/wiki/File:Kheer.jpg) |
| dish:m-st-1 | Sapra5379 | CC BY-SA 4.0 | [Gulab-jamun-wallpaper-1.jpg](https://commons.wikimedia.org/wiki/File:Gulab-jamun-wallpaper-1.jpg) |
| dish:m-st-2 | Shaharbano | CC BY-SA 4.0 | [Ras Malai 2.JPG](https://commons.wikimedia.org/wiki/File:Ras_Malai_2.JPG) |
| dish:m-eb-2 | Gannu03 | CC BY-SA 4.0 | [Poha 4.jpg](https://commons.wikimedia.org/wiki/File:Poha_4.jpg) |
| dish:m-eb-3 | Thamizhpparithi Maari | CC BY-SA 4.0 | [A photo of Upma.jpg](https://commons.wikimedia.org/wiki/File:A_photo_of_Upma.jpg) |
| dish:m-eb-5 | Rainer Z ... | CC BY-SA 3.0 | [Toast-3.jpg](https://commons.wikimedia.org/wiki/File:Toast-3.jpg) |
| dish:m-eb-6 | Dhaval Surana | CC BY-SA 4.0 | [Poha and Chai.jpg](https://commons.wikimedia.org/wiki/File:Poha_and_Chai.jpg) |
| dish:m-eb-7 | Mae Mu | CC0 | [Foodiesfeed.com pouring-honey-on-pancakes-with-walnuts.jpg](https://commons.wikimedia.org/wiki/File:Foodiesfeed.com_pouring-honey-on-pancakes-with-walnuts.jpg) |
| dish:m-eb-8 | Dadhichbittu007 | CC BY-SA 4.0 | [Chai In Sakora.jpg](https://commons.wikimedia.org/wiki/File:Chai_In_Sakora.jpg) |
| dish:m-eb-9 | rawpixel.com | CC0 | [Orangejuice.jpg](https://commons.wikimedia.org/wiki/File:Orangejuice.jpg) |
