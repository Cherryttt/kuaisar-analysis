-- Run through scripts/verify_mysql.py to substitute the CSV paths and line endings.
CREATE TEMPORARY TABLE load_audit (warning_count INT CHECK (warning_count = 0));
START TRANSACTION;
DELETE FROM rec_events;
DELETE FROM search_results;
DELETE FROM user_features;
DELETE FROM item_features;

LOAD DATA LOCAL INFILE '__rec_clean__' INTO TABLE rec_events
CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '"'
LINES TERMINATED BY '__newline_rec_clean__' IGNORE 1 LINES
(event_id,user_id,@item_id,@event_time,event_date,@playing_time,@duration_ms,@click,@like_flag,@search_flag,@search_item_related,@valid_play,@valid_duration,@complete_proxy)
SET item_id=NULLIF(@item_id,''), event_time=NULLIF(@event_time,''),
    playing_time=NULLIF(@playing_time,''), duration_ms=NULLIF(@duration_ms,''),
    click=NULLIF(@click,''), like_flag=NULLIF(@like_flag,''), search_flag=NULLIF(@search_flag,''),
    search_item_related=NULLIF(@search_item_related,''), valid_play=NULLIF(@valid_play,''),
    valid_duration=NULLIF(@valid_duration,''), complete_proxy=NULLIF(TRIM(TRAILING '\r' FROM @complete_proxy),'');
GET DIAGNOSTICS @load_warnings = NUMBER;
INSERT INTO load_audit VALUES (@load_warnings);
LOAD DATA LOCAL INFILE '__search_results_clean__' INTO TABLE search_results
CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '"'
LINES TERMINATED BY '__newline_search_results_clean__' IGNORE 1 LINES
(result_id,user_id,session_id,@session_time,event_date,@search_source,@item_id,@item_type,@click_cnt)
SET session_time=NULLIF(@session_time,''), search_source=NULLIF(@search_source,''),
    item_id=NULLIF(@item_id,''), item_type=NULLIF(@item_type,''),
    click_cnt=NULLIF(TRIM(TRAILING '\r' FROM @click_cnt),'');
GET DIAGNOSTICS @load_warnings = NUMBER;
INSERT INTO load_audit VALUES (@load_warnings);
LOAD DATA LOCAL INFILE '__user_features__' INTO TABLE user_features
CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '"'
LINES TERMINATED BY '__newline_user_features__' IGNORE 1 LINES
(user_id,@search_active_level,@rec_active_level)
SET search_active_level=NULLIF(@search_active_level,''),
    rec_active_level=NULLIF(TRIM(TRAILING '\r' FROM @rec_active_level),'');
GET DIAGNOSTICS @load_warnings = NUMBER;
INSERT INTO load_audit VALUES (@load_warnings);
LOAD DATA LOCAL INFILE '__item_features__' INTO TABLE item_features
CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '"'
LINES TERMINATED BY '__newline_item_features__' IGNORE 1 LINES
(item_id,@category)
SET first_level_category_name=NULLIF(TRIM(TRAILING '\r' FROM @category),'');
GET DIAGNOSTICS @load_warnings = NUMBER;
INSERT INTO load_audit VALUES (@load_warnings);
COMMIT;
