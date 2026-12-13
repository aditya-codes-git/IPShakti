alter table ipshakti.sources drop constraint if exists sources_topic_check;
alter table ipshakti.sources add constraint sources_topic_check
  check (topic in ('patent','pct','ayush','food','biodiversity','gi','trademark','copyright','design','trade_secret','plant_variety','cosmetics','advertising','pharmacopoeia','trips','cbd','nagoya','gratk','madrid','hague','budapest','market_access','eu_herbal','us_botanical','nutraceutical','drug_advertising'));
